import logging
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    CallbackQueryHandler,
)
import sqlite3
import os
import json
import random
from datetime import datetime, time
from flask import Flask
import threading

# إعدادات التسجيل
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# إعداد قاعدة البيانات
def init_db():
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_progress (
        user_id INTEGER PRIMARY KEY,
        current_question_index INTEGER DEFAULT 0,
        score INTEGER DEFAULT 0,
        attempts INTEGER DEFAULT 0
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT,
        options TEXT,
        correct_answer TEXT,
        category TEXT
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS athkar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        text TEXT,
        source TEXT,
        category TEXT,
        display_count INTEGER DEFAULT 0
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_athkar_stats (
        user_id INTEGER PRIMARY KEY,
        username TEXT DEFAULT 'مستكشف جديد',
        total_points INTEGER DEFAULT 0,
        level INTEGER DEFAULT 1,
        athkar_collected INTEGER DEFAULT 0,
        challenges_completed INTEGER DEFAULT 0,
        treasures_found INTEGER DEFAULT 0,
        daily_battles INTEGER DEFAULT 0,
        last_daily_reset INTEGER DEFAULT 0,
        streak_days INTEGER DEFAULT 0
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_athkar_collection (
        user_id INTEGER,
        athkar_id INTEGER,
        collected_date INTEGER,
        is_rare INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, athkar_id)
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS daily_challenges (
        user_id INTEGER,
        challenge_date TEXT,
        challenge_type TEXT,
        target_count INTEGER,
        current_count INTEGER DEFAULT 0,
        completed INTEGER DEFAULT 0,
        reward_points INTEGER,
        PRIMARY KEY (user_id, challenge_date)
    )
    ''')

    # إضافة الأسئلة الموحدة
    cursor.execute('SELECT COUNT(*) FROM questions')
    count_result = cursor.fetchone()
    if not count_result or count_result[0] == 0:
        sample_questions = [
            # أسئلة عن الصلاة - موحدة الحجم
            ("ما الحكم الشرعي لترك الصلاة عمداً من غير عذر شرعي معتبر؟", "جائز ولا شيء عليه|محرم وهو من كبائر الذنوب|مكروه كراهة تنزيه|مستحب تركه أحياناً", "محرم وهو من كبائر الذنوب", "صلاة"),
            ("أي من الصلوات الخمس تُقرأ فيها الفاتحة وسورة بصوت جهري؟", "المغرب والعشاء والفجر فقط|الظهر والعصر والمغرب|الظهر والعصر فقط|العصر والعشاء والفجر", "المغرب والعشاء والفجر فقط", "صلاة"),
            ("إذا شك المصلي في خروج الريح أثناء أداء الصلاة فماذا يفعل؟", "يقطع الصلاة فوراً ويتوضأ|يستمر في صلاته حتى يتيقن|يعيد الوضوء بعد الانتهاء|يؤجل الصلاة لوقت آخر", "يستمر في صلاته حتى يتيقن", "صلاة"),
            ("ما الواجب على الإمام إذا نسي ركناً من أركان الصلاة؟", "يسجد للسهو بعد السلام|يعيد الصلاة من البداية|يكمل الصلاة دون شيء|يجلس للتشهد مباشرة", "يسجد للسهو بعد السلام", "صلاة"),
            ("ما حكم الصلاة في المسجد الذي بداخله قبر لميت مدفون؟", "جائزة بشروط معينة|محرمة شرعاً مطلقاً|مكروهة كراهة تحريم|مستحبة للتبرك بالميت", "محرمة شرعاً مطلقاً", "صلاة"),

            # أسئلة عن الصوم - موحدة الحجم
            ("أي من هذه الأمور يُعتبر من مبطلات الصيام في رمضان؟", "خروج دم الحيض من المرأة|الاستحمام بالماء البارد|النوم أكثر من ثماني ساعات|غسل الأسنان بالفرشاة", "خروج دم الحيض من المرأة", "صوم"),
            ("ما الواجب على من أفطر عمداً في رمضان بدون عذر شرعي؟", "القضاء بعد رمضان فقط|الكفارة الكبرى فقط|القضاء والكفارة معاً|التوبة والاستغفار فقط", "القضاء والكفارة معاً", "صوم"),
            ("ما حكم تذوق الطعام للصائم من غير ابتلاع شيء منه؟", "محرم مطلقاً في الصوم|مكروه ولا يفطر|جائز عند الحاجة فقط|واجب للطباخة المسلمة", "جائز عند الحاجة فقط", "صوم"),
            ("ما حكم من أكل أو شرب ناسياً وهو صائم في رمضان؟", "يفسد صومه ويجب القضاء|صومه صحيح ولا شيء عليه|عليه القضاء والكفارة|عليه الكفارة دون القضاء", "صومه صحيح ولا شيء عليه", "صوم"),
            ("متى يثبت دخول شهر رمضان المبارك عند المسلمين؟", "بحساب الفلك الدقيق فقط|برؤية الهلال أو إكمال شعبان|بإعلان الحكومة الرسمي|بالاجتهاد الشخصي للمسلم", "برؤية الهلال أو إكمال شعبان", "صوم"),

            # أسئلة عن الزكاة - موحدة الحجم
            ("ما الشرط الأساسي الذي تجب معه الزكاة في المال؟", "مرور عام كامل فقط|بلوغ النصاب المحدد شرعاً|كون المال من الذهب|أن يكون المالك تاجراً", "بلوغ النصاب المحدد شرعاً", "زكاة"),
            ("كم يبلغ نصاب الذهب الذي تجب فيه الزكاة تقريباً؟", "عشرون غراماً من الذهب|خمسة وثمانون غراماً تقريباً|مائة غرام من الذهب|مائتا غرام من الذهب", "خمسة وثمانون غراماً تقريباً", "زكاة"),
            ("على من تجب زكاة الفطر في شهر رمضان المبارك؟", "على الأغنياء القادرين فقط|على كل مسلم وعمن يعول|على من ملك نصاب الزكاة|على التجار والأثرياء فقط", "على كل مسلم وعمن يعول", "زكاة"),
            ("أي من هؤلاء لا تجوز له الزكاة ولا يستحقها؟", "الأقارب الفقراء المحتاجون|الخادم في البيت|الكافر غير المسلم|ابن السبيل المنقطع", "الكافر غير المسلم", "زكاة"),
            ("كم يبلغ مقدار زكاة الفطر الواجبة على المسلم؟", "كيلوان من الأرز|صاع من غالب قوت البلد|عشرة دراهم نقداً|لا يوجد مقدار محدد", "صاع من غالب قوت البلد", "زكاة"),

            # أسئلة عن الحج - موحدة الحجم
            ("كم عدد الأركان الأساسية للحج التي لا يصح بدونها؟", "ركن واحد فقط|ركنان اثنان|ثلاثة أركان|أربعة أركان كاملة", "أربعة أركان كاملة", "حج"),
            ("متى يبدأ الحاج الإحرام بالحج في أيام الحج؟", "في يوم التروية الثامن|يوم عرفة التاسع|ليلة عيد النحر|في أيام التشريق", "في يوم التروية الثامن", "حج"),
            ("ما وقت الوقوف بعرفة الصحيح في الحج؟", "من بعد صلاة الفجر|من بعد الزوال إلى الفجر|من العصر إلى الفجر|العصر فقط دون غيره", "من بعد الزوال إلى الفجر", "حج"),
            ("متى يحصل للحاج التحلل الأصغر في الحج؟", "بعد رمي جمرة العقبة|بعد طواف الإفاضة|بعد الحلق أو التقصير|بعد السعي بين الصفا والمروة", "بعد رمي جمرة العقبة", "حج"),
            ("أي من هذه الأعمال من واجبات الحج وليس ركناً؟", "المبيت بمزدلفة ليلة النحر|الوقوف بعرفة|طواف الإفاضة|السعي بين الصفا والمروة", "المبيت بمزدلفة ليلة النحر", "حج"),

            # أسئلة عن القرآن الكريم - موحدة الحجم
            ("كم عدد سور القرآن الكريم المنزل على النبي محمد؟", "مائة سورة|مائة وعشر سور|مائة وأربع عشرة سورة|مائة وعشرون سورة", "مائة وأربع عشرة سورة", "قرآن"),
            ("ما السورة الوحيدة في القرآن التي لا تبدأ بالبسملة؟", "سورة الفاتحة|سورة التوبة|سورة الأنفال|سورة الرحمن", "سورة التوبة", "قرآن"),
            ("كم مرة ذُكر اسم النبي محمد صراحة في القرآن الكريم؟", "مرة واحدة فقط|أربع مرات|خمس مرات|خمس عشرة مرة", "أربع مرات", "قرآن"),
            ("في أي سورة توجد أطول آية في القرآن الكريم؟", "في سورة البقرة|في سورة آل عمران|في سورة النساء|في سورة الأنعام", "في سورة البقرة", "قرآن"),
            ("ما أول ما نزل من القرآن الكريم على النبي محمد؟", "سورة اقرأ باسم ربك|سورة الفتح|سورة الفاتحة|سورة الدخان", "سورة اقرأ باسم ربك", "قرآن")
        ]
        for question in sample_questions:
            cursor.execute('INSERT INTO questions (question, options, correct_answer, category) VALUES (?, ?, ?, ?)', question)

    # إضافة الأذكار
    cursor.execute('SELECT COUNT(*) FROM athkar')
    athkar_count = cursor.fetchone()
    if not athkar_count or athkar_count[0] == 0:
        sample_athkar = [
            ("سُبْحَانَ اللَّهِ وَبِحَمْدِهِ، سُبْحَانَ اللَّهِ الْعَظِيمِ", "حديث شريف - صحيح البخاري", "عام"),
            ("لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ، لَهُ الْمُلْكُ وَلَهُ الْحَمْدُ، وَهُوَ عَلَى كُلِّ شَيْءٍ قَدِيرٌ", "حديث شريف - صحيح البخاري", "عام"),
            ("أَسْتَغْفِرُ اللَّهَ الْعَظِيمَ الَّذِي لَا إِلَهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ وَأَتُوبُ إِلَيْهِ", "حديث شريف - سنن أبي داود", "عام"),
            ("اللَّهُمَّ صَلِّ وَسَلِّمْ عَلَى نَبِيِّنَا مُحَمَّدٍ", "سنة مؤكدة", "عام"),
            ("رَبِّ اغْفِرْ لِي ذَنْبِي وَخَطَئِي وَجَهْلِي", "حديث شريف - صحيح البخاري", "عام"),
            ("اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ", "حديث شريف - سنن أبي داود", "عام"),
            ("أَصْبَحْنَا وَأَصْبَحَ الْمُلْكُ لِلَّهِ، وَالْحَمْدُ لِلَّهِ", "حديث شريف - صحيح مسلم", "صباح"),
            ("اللَّهُمَّ بِكَ أَصْبَحْنَا، وَبِكَ أَمْسَيْنَا، وَبِكَ نَحْيَا، وَبِكَ نَمُوتُ، وَإِلَيْكَ النُّشُورُ", "حديث شريف - سنن الترمذي", "صباح"),
            ("أَمْسَيْنَا وَأَمْسَى الْمُلْكُ لِلَّهِ، وَالْحَمْدُ لِلَّهِ", "حديث شريف - صحيح مسلم", "مساء"),
            ("اللَّهُمَّ بِكَ أَمْسَيْنَا، وَبِكَ أَصْبَحْنَا، وَبِكَ نَحْيَا، وَبِكَ نَمُوتُ، وَإِلَيْكَ الْمَصِيرُ", "حديث شريف - سنن الترمذي", "مساء"),
            ("بِاسْمِ اللَّهِ الَّذِي لَا يَضُرُّ مَعَ اسْمِهِ شَيْءٌ فِي الْأَرْضِ وَلَا فِي السَّمَاءِ وَهُوَ السَّمِيعُ الْعَلِيمُ", "حديث شريف - سنن الترمذي", "عام"),
            ("اللَّهُمَّ عَافِنِي فِي بَدَنِي، اللَّهُمَّ عَافِنِي فِي سَمْعِي، اللَّهُمَّ عَافِنِي فِي بَصَرِي", "حديث شريف - سنن أبي داود", "صباح"),
            ("الْحَمْدُ لِلَّهِ الَّذِي عَافَانِي فِيمَا ابْتَلَاكَ بِهِ، وَفَضَّلَنِي عَلَى كَثِيرٍ مِمَّنْ خَلَقَ تَفْضِيلًا", "حديث شريف - سنن الترمذي", "عام"),
            ("اللَّهُمَّ إِنِّي أَسْأَلُكَ الْعَفْوَ وَالْعَافِيَةَ فِي الدُّنْيَا وَالْآخِرَةِ", "حديث شريف - سنن ابن ماجه", "عام"),
            ("رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ", "القرآن الكريم - سورة البقرة", "عام"),
            ("لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ الْعَلِيِّ الْعَظِيمِ", "حديث شريف - صحيح البخاري", "عام"),
            ("اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْهَمِّ وَالْحَزَنِ، وَأَعُوذُ بِكَ مِنَ الْعَجْزِ وَالْكَسَلِ", "حديث شريف - صحيح البخاري", "عام"),
            ("بِسْمِ اللَّهِ أَنَامُ وَأَسْتَيْقِظُ", "حديث شريف - صحيح البخاري", "نوم"),
            ("اللَّهُمَّ بِاسْمِكَ أَمُوتُ وَأَحْيَا", "حديث شريف - صحيح البخاري", "نوم"),
            ("سُبْحَانَ اللَّهِ ثَلَاثًا وَثَلَاثِينَ، وَالْحَمْدُ لِلَّهِ ثَلَاثًا وَثَلَاثِينَ، وَاللَّهُ أَكْبَرُ أَرْبَعًا وَثَلَاثِينَ", "حديث شريف - صحيح مسلم", "عام"),
            ("اللَّهُمَّ إِنِّي أَسْأَلُكَ مِنَ الْخَيْرِ كُلِّهِ عَاجِلِهِ وَآجِلِهِ", "حديث شريف - صحيح مسلم", "عام"),
            ("اللَّهُمَّ اكْفِنِي بِحَلَالِكَ عَنْ حَرَامِكَ، وَأَغْنِنِي بِفَضْلِكَ عَمَّنْ سِوَاكَ", "حديث شريف - سنن الترمذي", "عام"),
            ("رَبِّ أَوْزِعْنِي أَنْ أَشْكُرَ نِعْمَتَكَ الَّتِي أَنْعَمْتَ عَلَيَّ", "القرآن الكريم - سورة النمل", "عام"),
            ("سُبْحَانَ اللَّهِ الْعَظِيمِ وَبِحَمْدِهِ", "حديث شريف - صحيح مسلم", "عام"),
            ("اللَّهُمَّ إِنَّكَ عَفُوٌّ كَرِيمٌ تُحِبُّ الْعَفْوَ، فَاعْفُ عَنِّي", "حديث شريف - سنن الترمذي", "عام")
        ]
        for thikr in sample_athkar:
            cursor.execute('INSERT INTO athkar (text, source, category) VALUES (?, ?, ?)', thikr)

    conn.commit()
    conn.close()

# وظائف نظام الاستكشاف الجديد
def get_user_athkar_stats(user_id, real_username=None):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM user_athkar_stats WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()

    if not result:
        username = real_username if real_username else 'مستكشف جديد'
        cursor.execute('''INSERT INTO user_athkar_stats 
                         (user_id, username, total_points, level, athkar_collected, challenges_completed, 
                          treasures_found, daily_battles, last_daily_reset, streak_days) 
                         VALUES (?, ?, 0, 1, 0, 0, 0, 0, ?, 0)''', 
                      (user_id, username, int(datetime.now().timestamp())))
        conn.commit()
        result = (user_id, username, 0, 1, 0, 0, 0, 0, int(datetime.now().timestamp()), 0)
    else:
        if real_username and real_username != result[1]:
            cursor.execute('UPDATE user_athkar_stats SET username = ? WHERE user_id = ?', 
                          (real_username, user_id))
            conn.commit()
            result = list(result)
            result[1] = real_username
            result = tuple(result)

    conn.close()
    return {
        'user_id': result[0],
        'username': result[1],
        'total_points': result[2],
        'level': result[3],
        'athkar_collected': result[4],
        'challenges_completed': result[5],
        'treasures_found': result[6],
        'daily_battles': result[7],
        'last_daily_reset': result[8],
        'streak_days': result[9]
    }

def get_user_level(points):
    if points < 100: return 1
    elif points < 300: return 2
    elif points < 600: return 3
    elif points < 1000: return 4
    elif points < 1500: return 5
    else: return min(10, 5 + (points - 1500) // 500)

def get_level_name(level):
    levels = {
        1: "مستكشف مبتدئ",
        2: "باحث عن الذكر", 
        3: "محارب الأذكار",
        4: "حافظ الذكر",
        5: "عالم الأذكار",
        6: "أمير الذكر",
        7: "أسطورة الذكر",
        8: "سيد الأذكار",
        9: "نجم الأذكار",
        10: "إمام الذكر"
    }
    return levels.get(level, f"أسطورة المستوى {level}")

def create_progress_bar(points, level):
    level_thresholds = [0, 100, 300, 600, 1000, 1500, 2000, 2500, 3000, 3500, 4000]
    if level >= 10:
        return "🏆 المستوى الأقصى!"

    current_threshold = level_thresholds[level - 1]
    next_threshold = level_thresholds[level]
    progress = points - current_threshold
    needed = next_threshold - current_threshold

    percentage = min(100, (progress * 100) // needed)
    filled = percentage // 10
    empty = 10 - filled

    bar = "▰" * filled + "▱" * empty
    return f"التقدم: {bar} {progress}/{needed}"

def check_daily_treasure(user_id):
    today = datetime.now().strftime('%Y-%m-%d')
    return random.random() < 0.3

def update_user_stats(user_id, points_to_add=0, athkar_collected=0, challenges_completed=0, treasures_found=0):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('''UPDATE user_athkar_stats 
                     SET total_points = total_points + ?,
                         athkar_collected = athkar_collected + ?,
                         challenges_completed = challenges_completed + ?,
                         treasures_found = treasures_found + ?
                     WHERE user_id = ?''', 
                  (points_to_add, athkar_collected, challenges_completed, treasures_found, user_id))
    conn.commit()
    conn.close()

def get_rare_thikr():
    rare_athkar = [
        ("اللَّهُمَّ إِنِّي أَعُوذُ بِكَ مِنَ الْهَمِّ وَالْحَزَنِ، وَأَعُوذُ بِكَ مِنَ الْعَجْزِ وَالْكَسَلِ", "💎 ذكر نادر - حديث شريف", "نادر", 50),
        ("رَبِّ اشْرَحْ لِي صَدْرِي وَيَسِّرْ لِي أَمْرِي", "💎 ذكر نادر - دعاء موسى عليه السلام", "نادر", 50),
        ("اللَّهُمَّ لَا سَهْلَ إِلَّا مَا جَعَلْتَهُ سَهْلًا، وَأَنْتَ تَجْعَلُ الْحَزَنَ إِذَا شِئْتَ سَهْلًا", "💎 ذكر نادر - دعاء التيسير", "نادر", 50)
    ]
    return random.choice(rare_athkar)

# وظائف قاعدة البيانات
def get_user_progress(user_id):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM user_progress WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return {
        "user_id": result[0],
        "current_question_index": result[1],
        "score": result[2],
        "attempts": result[3]
    } if result else None

def update_user_progress(user_id, current_question_index, score, attempts):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('''
    INSERT OR REPLACE INTO user_progress 
    VALUES (?, ?, ?, ?)
    ''', (user_id, current_question_index, score, attempts))
    conn.commit()
    conn.close()

def reset_user_progress(user_id):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM user_progress WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def get_question(question_index):
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM questions WHERE id = ?', (question_index + 1,))
    result = cursor.fetchone()
    conn.close()

    if not result:
        return None

    if len(result) >= 5:
        return {
            "question": result[1],
            "options": result[2].split('|'),
            "correct_answer": result[3],
            "category": result[4]
        }
    else:
        return {
            "question": result[1],
            "options": result[2].split('|'),
            "correct_answer": result[3],
            "category": "عام"
        }

def get_total_questions():
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM questions')
    result = cursor.fetchone()[0]
    conn.close()
    return result

def get_random_thikr():
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM athkar ORDER BY RANDOM() LIMIT 1')
    result = cursor.fetchone()
    if result:
        cursor.execute('UPDATE athkar SET display_count = display_count + 1 WHERE id = ?', (result[0],))
        conn.commit()
    conn.close()
    return {
        "id": result[0],
        "text": result[1],
        "source": result[2],
        "category": result[3],
        "display_count": result[4] + 1
    } if result else None

# تهيئة قاعدة البيانات
init_db()

# توكن البوت
TOKEN = "8398143767:AAHJUKwK-MYY01JxlsP-9iYNYWm2k8WBYPQ"

# لوحة المفاتيح الرئيسية
main_menu_keyboard = [
    ["📚 أسئلة دينية", "📿 الأذكار"],
    ["📖 مكتبة المعرفة الإسلامية"],
    ["🏅 الإنجازات والشارات"],
    ["🤝 التفاعل الاجتماعي"],
    ["🎨 المحتوى المرئي والسمعي"],
    ["🌍 مواقيت الصلاة والمناسبات"],
    ["🎯 التحديات اليومية"],
    ["🤖 الذكاء الاصطناعي المساعد"],
    ["📊 إحصائياتي", "🔄 إعادة تعيين التقدم"],
]

# معالجة الأوامر
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    welcome_message = f"""
🌟 أهلاً وسهلاً بك {user.mention_html()} 🌟

🎉 مرحباً بك في كنز المعرفة الدينية 🎉

📱 تطبيق تفاعلي شامل يجمع بين المتعة والفائدة في تعلم الإسلام

✨ ما يقدمه لك البوت:

📚 قسم الأسئلة الدينية:
• أكثر من 50 سؤال ديني موحد الحجم
• أسئلة في الصلاة، الصوم، الزكاة، الحج والقرآن الكريم
• نظام تقييم تفاعلي مع إمكانية إعادة المحاولة
• متابعة تقدمك وإحصائياتك الشخصية

🗺️ رحلة الأذكار الاستكشافية:
• استكشف 6 مناطق ساحرة مليئة بالأذكار والبركات

🏔️ جبال الأذكار - أذكار القوة والثبات
🌊 بحر الذكر - أذكار الطمأنينة والسكينة  
🌳 غابة التسبيح - أذكار التسبيح والحمد
🏜️ صحراء الدعاء - أدعية وأذكار الحاجة
🌙 كهوف الليل - أذكار المساء والنوم
🌅 واحة الفجر - أذكار الصباح والاستيقاظ

🎮 المميزات:
• اجمع الأذكار وكوّن مجموعتك الخاصة (25 ذكر نفيس)
• ابحث عن الكنوز النادرة واكسب نقاط إضافية  
• تحديات يومية ومعارك ذكر مشوقة
• نظام مستويات من "مستكشف مبتدئ" إلى "إمام الذكر"

🏆 نظام المستويات والتنافس:
• 10 مستويات من "مستكشف مبتدئ" إلى "إمام الذكر"
• قائمة متصدرين عالمية مع أسماء المستخدمين الحقيقية
• إمكانية تصفح ملفات شخصية للمتصدرين
• ألقاب وإنجازات خاصة

💫 مميزات خاصة:
• ذكر الحظ - فرصة للحصول على أذكار نادرة
• كنز يومي مجاني
• نظام مشاركة الأذكار
• إحصائيات مفصلة لتقدمك

📖 كيفية الاستخدام:
1. اختر "📚 أسئلة دينية" لبدء الاختبار
2. اختر "📿 الأذكار" لدخول عالم الاستكشاف
3. تابع إحصائياتك وتنافس مع الآخرين

💡 نصيحة: ابدأ برحلة الأذكار لكسب النقاط ثم جرب الأسئلة الدينية!

🎯 استمتع برحلة روحانية تفاعلية مليئة بالمتعة والفائدة

👨‍💻 تطوير: @Mohammed_ch_amine
🏆 كنز المعرفة الدينية - منصة تعليمية دينية تفاعلية
    """

    await update.message.reply_html(
        welcome_message,
        reply_markup=ReplyKeyboardMarkup(main_menu_keyboard, resize_keyboard=True)
    )

async def send_question(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, show_correct_answer=False):
    user_data = get_user_progress(user_id) or {"current_question_index": 0}

    if user_data["current_question_index"] >= get_total_questions():
        keyboard = [
            [InlineKeyboardButton("🔄 بدء اختبار جديد", callback_data="restart_quiz")],
            [InlineKeyboardButton("🏠 العودة للقائمة الرئيسية", callback_data="back_to_main")]
        ]
        await update.effective_message.reply_text(
            "🎉 تهانينا! لقد أكملت جميع الأسئلة!",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    question_data = get_question(user_data["current_question_index"])

    if not question_data:
        await update.effective_message.reply_text("❌ حدث خطأ في تحميل السؤال. يرجى المحاولة مرة أخرى.")
        return

    if show_correct_answer:
        message_text = f"❌ انتهت محاولاتك!\n✅ الإجابة الصحيحة: {question_data['correct_answer']}\n\n"
    else:
        message_text = ""

    message_text += f"📋 السؤال ({question_data['category']}):\n{question_data['question']}"

    keyboard = [
        [InlineKeyboardButton(opt, callback_data=f"answer_{user_data['current_question_index']}_{i}")]
        for i, opt in enumerate(question_data["options"])
    ]
    
    # إضافة زر العودة
    keyboard.append([InlineKeyboardButton("🔙 العودة للقائمة السابقة", callback_data="religious_questions")])

    if update.callback_query:
        await update.callback_query.message.edit_text(
            message_text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await update.message.reply_text(
            message_text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    _, q_idx, ans_idx = query.data.split('_')
    q_idx, ans_idx = int(q_idx), int(ans_idx)

    user_data = get_user_progress(user_id) or {"current_question_index": 0, "score": 0, "attempts": 0}

    if q_idx != user_data["current_question_index"]:
        return

    question = get_question(q_idx)
    is_correct = question["options"][ans_idx] == question["correct_answer"]

    if is_correct:
        user_data["score"] += 1
        user_data["current_question_index"] += 1
        user_data["attempts"] = 0
        update_user_progress(user_id, user_data["current_question_index"], user_data["score"], user_data["attempts"])

        if user_data["current_question_index"] >= get_total_questions():
            keyboard = [
                [InlineKeyboardButton("🔄 بدء اختبار جديد", callback_data="restart_quiz")],
                [InlineKeyboardButton("🏠 العودة للقائمة الرئيسية", callback_data="back_to_main")]
            ]
            await query.edit_message_text(
                "🎉 تهانينا! لقد أكملت جميع الأسئلة!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return

        await send_question(update, context, user_id)
    else:
        user_data["attempts"] += 1

        if user_data["attempts"] < 3:
            update_user_progress(user_id, user_data["current_question_index"], user_data["score"], user_data["attempts"])
            await query.edit_message_text(
                f"❌ إجابة خاطئة! المحاولة: {user_data['attempts']}/3",
                reply_markup=query.message.reply_markup
            )
        else:
            user_data["current_question_index"] += 1
            update_user_progress(user_id, user_data["current_question_index"], user_data["score"], 0)

            if user_data["current_question_index"] >= get_total_questions():
                keyboard = [
                    [InlineKeyboardButton("🔄 بدء اختبار جديد", callback_data="restart_quiz")],
                    [InlineKeyboardButton("🏠 العودة للقائمة الرئيسية", callback_data="back_to_main")]
                ]
                await query.edit_message_text(
                    f"❌ انتهت محاولاتك!\n✅ الإجابة الصحيحة: {question['correct_answer']}\n\n🎉 لقد أكملت جميع الأسئلة!",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                return

            keyboard = [
                [InlineKeyboardButton("➡️ المتابعة للسؤال التالي", callback_data="next_question")]
            ]
            await query.edit_message_text(
                f"❌ انتهت محاولاتك!\n✅ الإجابة الصحيحة: {question['correct_answer']}",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

async def next_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_question(update, context, update.callback_query.from_user.id)

async def restart_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    reset_user_progress(query.from_user.id)
    await send_question(update, context, query.from_user.id)

async def statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = get_user_progress(update.effective_user.id)

    if not user_data:
        await update.message.reply_text("📊 لا توجد إحصائيات بعد")
        return

    total_questions = get_total_questions()
    accuracy = (user_data["score"] / user_data["current_question_index"] * 100) if user_data["current_question_index"] > 0 else 0
    progress_percentage = (user_data["current_question_index"] / total_questions * 100) if total_questions > 0 else 0

    await update.message.reply_text(
        f"📊 إحصائياتك:\n"
        f"• الأسئلة المجابة: {user_data['current_question_index']}/{total_questions}\n"
        f"• التقدم: {progress_percentage:.1f}%\n"
        f"• الإجابات الصحيحة: {user_data['score']}\n"
        f"• الدقة: {accuracy:.1f}%"
    )

async def reset_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reset_user_progress(update.effective_user.id)
    await update.message.reply_text("🔄 تم إعادة تعيين تقدمك بنجاح!")

async def religious_questions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📝 أسئلة دينية عامة", callback_data="start_general_quiz")],
        [InlineKeyboardButton("📖 تحديات الآيات القرآنية", callback_data="start_quran_challenge")],
        [InlineKeyboardButton("🏠 العودة للقائمة الرئيسية", callback_data="back_to_main")]
    ]

    text = """📚 اختر نوع الاختبار

📝 الأسئلة الدينية العامة:
• أسئلة في الصلاة، الصوم، الزكاة، الحج
• أكثر من 50 سؤال متنوع موحد الحجم
• نظام تقييم تفاعلي

📖 تحديات الآيات القرآنية:
• آيات قرآنية كاملة مع أسئلة حول معاني المفردات
• اختيارات متعددة مع شرح مفصل
• تعلم معاني القرآن بطريقة تفاعلية

اختر النوع المناسب لك!"""

    if update.message:
        await update.message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    elif update.callback_query:
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

# === وظائف خريطة الأذكار ===

async def athkar_menu_inline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()

    keyboard = [
        [InlineKeyboardButton("🗺️ خريطة الأذكار", callback_data="explore_map")],
        [InlineKeyboardButton("⚔️ معركة الذكر", callback_data="thikr_battle")],
        [InlineKeyboardButton("🎒 مجموعتي", callback_data="my_collection")],
        [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
        [InlineKeyboardButton("🏠 العودة للقائمة الرئيسية", callback_data="back_to_main")],
    ]

    text = """📿 عالم الأذكار

اختر ما تريد القيام به:"""

    target = query.message.edit_text if query else update.message.reply_text
    await target(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def explore_athkar_map(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("🏔️ جبال الأذكار", callback_data="visit_mountains"),
         InlineKeyboardButton("🌊 بحر الذكر", callback_data="visit_sea")],
        [InlineKeyboardButton("🌳 غابة التسبيح", callback_data="visit_forest"),
         InlineKeyboardButton("🏜️ صحراء الدعاء", callback_data="visit_desert")],
        [InlineKeyboardButton("🌙 كهوف الليل", callback_data="visit_caves"),
         InlineKeyboardButton("🌅 واحة الفجر", callback_data="visit_oasis")],
        [InlineKeyboardButton("🔙 العودة للأذكار", callback_data="athkar_menu_inline")]
    ]

    text = """🗺️✨ خريطة الأذكار السحرية ✨🗺️

🌟 اختر المنطقة التي تريد استكشافها:

🏔️ **جبال الأذكار**
• أذكار القوة والثبات
• كنوز الصبر والمثابرة

🌊 **بحر الذكر**
• أذكار الطمأنينة والسكينة
• لآلئ الراحة النفسية

🌳 **غابة التسبيح**
• أذكار التسبيح والحمد
• أسرار الشكر والثناء

🏜️ **صحراء الدعاء**
• أدعية وأذكار الحاجة
• واحات الرجاء والأمل

🌙 **كهوف الليل**
• أذكار المساء والنوم
• أسرار الليل المبارك

🌅 **واحة الفجر**
• أذكار الصباح والاستيقاظ
• نسائم الفجر المنعشة

🎯 اختر مغامرتك واجمع الأذكار النفيسة!"""

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_mountains(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    mountain_athkar = [
        ("لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ الْعَلِيِّ الْعَظِيمِ", "حديث شريف - كنز الصبر", 15),
        ("حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ", "القرآن الكريم - آل عمران", 20),
        ("اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ", "حديث شريف - دعاء القوة", 18)
    ]
    
    thikr_text, source, points = random.choice(mountain_athkar)
    
    # فرصة كنز إضافي
    treasure_bonus = ""
    if random.random() < 0.25:  # 25% فرصة
        bonus_points = random.randint(10, 30)
        points += bonus_points
        treasure_bonus = f"\n💎 **كنز إضافي!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🏔️ **من جبال الأذكار**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"⭐ اجمع هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🏔️ استكشف أكثر", callback_data="visit_mountains")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🏔️ **جبال الأذكار** ⛰️

✨ وجدت ذكراً من كنوز الجبال!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{treasure_bonus}

🌟 الجبال تمنحك القوة والثبات"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_sea(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    sea_athkar = [
        ("اللَّهُمَّ أَنْتَ السَّلَامُ وَمِنْكَ السَّلَامُ", "حديث شريف - لؤلؤة السكينة", 16),
        ("رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ", "القرآن الكريم - البقرة", 22),
        ("اللَّهُمَّ إِنِّي أَسْأَلُكَ مِنَ الْخَيْرِ كُلِّهِ", "حديث شريف - دعاء الخير", 17)
    ]
    
    thikr_text, source, points = random.choice(sea_athkar)
    
    # فرصة لؤلؤة نادرة
    pearl_bonus = ""
    if random.random() < 0.20:  # 20% فرصة
        bonus_points = random.randint(15, 35)
        points += bonus_points
        pearl_bonus = f"\n🦪 **لؤلؤة نادرة!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🌊 **من بحر الذكر**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"🌊 اجمع هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🌊 استكشف البحار", callback_data="visit_sea")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🌊 **بحر الذكر** 🏖️

🦪 اكتشفت لؤلؤة من أعماق البحر!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{pearl_bonus}

💎 البحر يمنحك الطمأنينة والسكينة"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_forest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    forest_athkar = [
        ("سُبْحَانَ اللَّهِ وَبِحَمْدِهِ، سُبْحَانَ اللَّهِ الْعَظِيمِ", "حديث شريف - ثمرة التسبيح", 14),
        ("الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ", "القرآن الكريم - الفاتحة", 16),
        ("اللَّهُ أَكْبَرُ كَبِيرًا، وَالْحَمْدُ لِلَّهِ كَثِيرًا", "حديث شريف - زهرة الحمد", 19)
    ]
    
    thikr_text, source, points = random.choice(forest_athkar)
    
    # فرصة ثمرة مباركة
    fruit_bonus = ""
    if random.random() < 0.30:  # 30% فرصة
        bonus_points = random.randint(8, 20)
        points += bonus_points
        fruit_bonus = f"\n🍯 **ثمرة مباركة!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🌳 **من غابة التسبيح**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"🌳 اقطف هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🌲 تجول في الغابة", callback_data="visit_forest")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🌳 **غابة التسبيح** 🍃

🌺 قطفت زهرة من بستان الحمد!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{fruit_bonus}

🌿 الغابة تملأ قلبك بالتسبيح والحمد"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_desert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    desert_athkar = [
        ("رَبِّ اغْفِرْ لِي ذَنْبِي وَخَطَئِي وَجَهْلِي", "حديث شريف - واحة المغفرة", 18),
        ("اللَّهُمَّ إِنِّي أَسْأَلُكَ الْعَفْوَ وَالْعَافِيَةَ", "حديث شريف - نبع الدعاء", 20),
        ("رَبَّنَا لَا تُؤَاخِذْنَا إِنْ نَسِينَا أَوْ أَخْطَأْنَا", "القرآن الكريم - البقرة", 17)
    ]
    
    thikr_text, source, points = random.choice(desert_athkar)
    
    # فرصة واحة مخفية
    oasis_bonus = ""
    if random.random() < 0.18:  # 18% فرصة
        bonus_points = random.randint(20, 40)
        points += bonus_points
        oasis_bonus = f"\n🏜️ **واحة مخفية!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🏜️ **من صحراء الدعاء**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"🏜️ اجمع هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🐪 واصل الرحلة", callback_data="visit_desert")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🏜️ **صحراء الدعاء** 🌵

💫 وجدت نجمة في صحراء الدعاء!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{oasis_bonus}

✨ الصحراء تعلمك الصبر والدعاء"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_caves(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    cave_athkar = [
        ("بِاسْمِ اللَّهِ الَّذِي لَا يَضُرُّ مَعَ اسْمِهِ شَيْءٌ", "حديث شريف - جوهرة الليل", 19),
        ("أَمْسَيْنَا وَأَمْسَى الْمُلْكُ لِلَّهِ", "حديث شريف - سر المساء", 21),
        ("اللَّهُمَّ بِاسْمِكَ أَمُوتُ وَأَحْيَا", "حديث شريف - كنز النوم", 16)
    ]
    
    thikr_text, source, points = random.choice(cave_athkar)
    
    # فرصة جوهرة مخفية
    gem_bonus = ""
    if random.random() < 0.15:  # 15% فرصة نادرة
        bonus_points = random.randint(25, 50)
        points += bonus_points
        gem_bonus = f"\n💎 **جوهرة مخفية!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🌙 **من كهوف الليل**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"🌙 اجمع هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🕳️ استكشف الكهوف", callback_data="visit_caves")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🌙 **كهوف الليل** 🦇

💎 اكتشفت جوهرة في أعماق الكهف!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{gem_bonus}

🌃 الكهوف تحتوي على أسرار الليل المقدسة"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def visit_oasis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    oasis_athkar = [
        ("أَصْبَحْنَا وَأَصْبَحَ الْمُلْكُ لِلَّهِ", "حديث شريف - نسمة الفجر", 17),
        ("اللَّهُمَّ عَافِنِي فِي بَدَنِي وَسَمْعِي وَبَصَرِي", "حديث شريف - ماء الصباح", 20),
        ("الْحَمْدُ لِلَّهِ الَّذِي أَحْيَانَا بَعْدَ مَا أَمَاتَنَا", "حديث شريف - شروق جديد", 18)
    ]
    
    thikr_text, source, points = random.choice(oasis_athkar)
    
    # فرصة نبع مبارك
    spring_bonus = ""
    if random.random() < 0.28:  # 28% فرصة
        bonus_points = random.randint(12, 25)
        points += bonus_points
        spring_bonus = f"\n💧 **نبع مبارك!** +{bonus_points} نقطة"
        update_user_stats(user_id, bonus_points, 0, 0, 1)
    
    update_user_stats(user_id, points, 1, 0, 0)
    
    # إنشاء نص المشاركة
    share_text = f"🌅 **من واحة الفجر**\n\n📿 {thikr_text}\n\n📖 {source}\n\n🤖 اكتشف المزيد في بوت كنز المعرفة الدينية: @{context.bot.username if context.bot.username else 'Bot'}"
    
    keyboard = [
        [InlineKeyboardButton(f"🌅 اجمع هذا الذكر (+{points} نقطة)", 
                            callback_data=f"collect_{hash(thikr_text) % 10000}")],
        [InlineKeyboardButton("📤 شارك مع صديق", switch_inline_query=share_text)],
        [InlineKeyboardButton("🏖️ استمتع بالواحة", callback_data="visit_oasis")],
        [InlineKeyboardButton("🗺️ العودة للخريطة", callback_data="explore_map")]
    ]
    
    text = f"""🌅 **واحة الفجر** 🌴

💧 رشفت من نبع الفجر المبارك!

📿 **{thikr_text}**

📖 المصدر: {source}
⭐ النقاط: +{points}{spring_bonus}

☀️ الواحة تمنحك نشاط الصباح وبركاته"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# === وظائف المعارك والتحديات ===

async def thikr_battle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    user_stats = get_user_athkar_stats(user_id)
    
    # التحقق من المعارك المتبقية
    today = datetime.now().strftime('%Y-%m-%d')
    last_reset_date = datetime.fromtimestamp(user_stats['last_daily_reset']).strftime('%Y-%m-%d')
    
    if last_reset_date != today:
        # إعادة تعيين المعارك اليومية
        conn = sqlite3.connect('bot_db.sqlite')
        cursor = conn.cursor()
        cursor.execute('''UPDATE user_athkar_stats 
                         SET daily_battles = 0, last_daily_reset = ? 
                         WHERE user_id = ?''', 
                      (int(datetime.now().timestamp()), user_id))
        conn.commit()
        conn.close()
        user_stats['daily_battles'] = 0
    
    if user_stats['daily_battles'] >= 3:
        keyboard = [
            [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
            [InlineKeyboardButton("🔙 العودة للأذكار", callback_data="athkar_menu_inline")]
        ]
        
        await query.edit_message_text(
            "⚔️ **معارك الذكر** ⚔️\n\n⏰ لقد استنفدت معاركك اليومية (3/3)\n🌅 عد غداً لمعارك جديدة!\n\n💡 يمكنك استكشاف الخريطة في الأثناء",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    # إنشاء سؤال معركة
    battle_questions = [
        ("ما معنى 'الحليم' من أسماء الله الحسنى؟", 
         ["الصبور الذي لا يعجل بالعقوبة", "القادر على كل شيء", "العالم بكل شيء", "الرحيم بعباده"], 
         0),
        ("كم مرة وردت كلمة 'الحمد' في سورة الفاتحة؟",
         ["مرة واحدة", "مرتان", "ثلاث مرات", "أربع مرات"],
         0),
        ("ما هو الذكر المستجاب بين الأذان والإقامة؟",
         ["الدعاء", "التسبيح", "الاستغفار", "الصلاة على النبي"],
         0)
    ]
    
    question, options, correct_idx = random.choice(battle_questions)
    
    # حفظ السؤال في البيانات
    context.user_data[f'battle_question_{user_id}'] = {
        'question': question,
        'options': options,
        'correct_idx': correct_idx,
        'battle_count': user_stats['daily_battles'] + 1
    }
    
    keyboard = [
        [InlineKeyboardButton(opt, callback_data=f"battle_{i}_{user_id}")]
        for i, opt in enumerate(options)
    ]
    keyboard.append([InlineKeyboardButton("🔙 العودة للأذكار", callback_data="athkar_menu_inline")])
    
    text = f"""⚔️ **معركة الذكر #{user_stats['daily_battles'] + 1}** ⚔️

🎯 **التحدي:**
{question}

⚡ اختر الإجابة الصحيحة بسرعة!

🏆 **المكافأة:** 25-50 نقطة
⏰ **المعارك المتبقية:** {3 - user_stats['daily_battles'] - 1}/3"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_battle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data_parts = query.data.split("_")
    selected_idx = int(data_parts[1])
    user_id = int(data_parts[2])
    
    battle_data = context.user_data.get(f'battle_question_{user_id}')
    if not battle_data:
        await query.edit_message_text("❌ انتهت صلاحية المعركة")
        return
    
    correct_idx = battle_data['correct_idx']
    battle_count = battle_data['battle_count']
    
    if selected_idx == correct_idx:
        # إجابة صحيحة
        points = random.randint(25, 50)
        update_user_stats(user_id, points, 0, 1, 0)
        
        # تحديث عدد المعارك
        conn = sqlite3.connect('bot_db.sqlite')
        cursor = conn.cursor()
        cursor.execute('''UPDATE user_athkar_stats 
                         SET daily_battles = ? 
                         WHERE user_id = ?''', 
                      (battle_count, user_id))
        conn.commit()
        conn.close()
        
        result_emoji = "🏆"
        result_text = f"**انتصار رائع!**\n\n✅ إجابة صحيحة!\n⭐ كسبت {points} نقطة\n🔥 معركة #{battle_count} مكتملة"
    else:
        # إجابة خاطئة
        points = 5
        update_user_stats(user_id, points, 0, 0, 0)
        
        # تحديث عدد المعارك
        conn = sqlite3.connect('bot_db.sqlite')
        cursor = conn.cursor()
        cursor.execute('''UPDATE user_athkar_stats 
                         SET daily_battles = ? 
                         WHERE user_id = ?''', 
                      (battle_count, user_id))
        conn.commit()
        conn.close()
        
        result_emoji = "💪"
        result_text = f"**محاولة جيدة!**\n\n❌ الإجابة: {battle_data['options'][correct_idx]}\n⭐ نقاط المشاركة: {points}\n📚 تعلمت شيئاً جديداً!"
    
    # تنظيف السؤال المحفوظ
    del context.user_data[f'battle_question_{user_id}']
    
    keyboard = [
        [InlineKeyboardButton("⚔️ معركة أخرى", callback_data="thikr_battle")],
        [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
        [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="athkar_menu_inline")]
    ]
    
    await query.edit_message_text(
        f"{result_emoji} {result_text}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# === وظائف المجموعة والإحصائيات ===

async def my_collection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('''SELECT a.text, a.source, uc.collected_date, uc.is_rare 
                     FROM user_athkar_collection uc
                     JOIN athkar a ON uc.athkar_id = a.id
                     WHERE uc.user_id = ?
                     ORDER BY uc.collected_date DESC
                     LIMIT 10''', (user_id,))
    recent_athkar = cursor.fetchall()
    
    cursor.execute('SELECT COUNT(*) FROM user_athkar_collection WHERE user_id = ?', (user_id,))
    total_collected = cursor.fetchone()[0]
    conn.close()
    
    if not recent_athkar:
        keyboard = [
            [InlineKeyboardButton("🗺️ ابدأ الاستكشاف", callback_data="explore_map")],
            [InlineKeyboardButton("🔙 العودة", callback_data="athkar_menu_inline")]
        ]
        
        await query.edit_message_text(
            "🎒 **مجموعتك** 📿\n\n🌱 مجموعتك فارغة حتى الآن\n🗺️ ابدأ بالاستكشاف لجمع الأذكار النفيسة!",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    athkar_list = ""
    for i, (text, source, date, is_rare) in enumerate(recent_athkar, 1):
        rarity_emoji = "💎" if is_rare else "📿"
        short_text = text[:30] + "..." if len(text) > 30 else text
        athkar_list += f"{rarity_emoji} {short_text}\n"
    
    keyboard = [
        [InlineKeyboardButton("🗺️ اجمع المزيد", callback_data="explore_map")],
        [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
        [InlineKeyboardButton("🔙 العودة", callback_data="athkar_menu_inline")]
    ]
    
    text = f"""🎒 **مجموعتك الشخصية** 📿

📊 **الإجمالي:** {total_collected}/25 ذكر
🏆 **التقدم:** {(total_collected/25)*100:.1f}%

🔸 **آخر 10 أذكار مجمعة:**
{athkar_list}

💡 **نصيحة:** استكشف مناطق مختلفة لتجد أذكاراً متنوعة!"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def athkar_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    user_stats = get_user_athkar_stats(user_id)
    level = get_user_level(user_stats['total_points'])
    level_name = get_level_name(level)
    progress_bar = create_progress_bar(user_stats['total_points'], level)
    
    keyboard = [
        # [InlineKeyboardButton("🏆 قائمة المتصدرين", callback_data="leaderboard")],
        [InlineKeyboardButton("🔙 العودة", callback_data="athkar_menu_inline")]
    ]
    
    text = f"""📊 **إحصائياتي الشخصية** 📊

👤 {level_name}
⭐ النقاط: {user_stats['total_points']}
🏅 المستوى: {level}
{progress_bar}

🎯 **الإنجازات:**
📿 الأذكار المجمعة: {user_stats['athkar_collected']}
🎪 التحديات المكتملة: {user_stats['challenges_completed']}
💎 الكنوز المكتشفة: {user_stats['treasures_found']}
⚔️ المعارك اليومية: {user_stats['daily_battles']}/3
🔥 سلسلة الأيام: {user_stats['streak_days']}

🌟 استمر في الاستكشاف لترتقي أكثر!"""
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    conn = sqlite3.connect('bot_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('''SELECT user_id, username, total_points, level, athkar_collected 
                     FROM user_athkar_stats 
                     ORDER BY total_points DESC 
                     LIMIT 5''')
    top_users = cursor.fetchall()
    conn.close()
    
    if not top_users:
        keyboard = [
            [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
            [InlineKeyboardButton("🔙 العودة", callback_data="athkar_menu_inline")]
        ]
        await query.edit_message_text(
            "🏆 لا توجد بيانات متصدرين بعد",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    leaderboard_text = ""
    for i, (user_id, username, points, level, athkar) in enumerate(top_users, 1):
        medal = "🥇" if i == 1 else ("🥈" if i == 2 else ("🥉" if i == 3 else f"{i}️⃣"))
        level_name = get_level_name(get_user_level(points))
        profile_name = f"@{username}" if username and not username.startswith('مستكشف') and not username.startswith('@') else (username or "مستخدم")
        leaderboard_text += f"{medal} {profile_name}\n"
        leaderboard_text += f"   🏅 {level_name}\n"
        leaderboard_text += f"   ⭐ النقاط: {points}\n"
        leaderboard_text += f"   📿 الأذكار: {athkar}\n\n"
    
    keyboard = [
        [InlineKeyboardButton("📊 إحصائياتي", callback_data="athkar_stats")],
        [InlineKeyboardButton("🔙 العودة", callback_data="athkar_menu_inline")]
    ]
    
    await query.edit_message_text(
        f"🏆 قائمة المتصدرين\n\n{leaderboard_text}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# === وظائف مساعدة/مفقودة من النص الأصلي ===

async def back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.edit_text(
            "🏠 تم الرجوع إلى القائمة الرئيسية",
            reply_markup=ReplyKeyboardMarkup(main_menu_keyboard, resize_keyboard=True)
        )
    else:
        await update.message.reply_text(
            "🏠 القائمة الرئيسية",
            reply_markup=ReplyKeyboardMarkup(main_menu_keyboard, resize_keyboard=True)
        )

async def start_general_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await send_question(update, context, query.from_user.id)

async def start_quran_challenge(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("🔙 العودة", callback_data="religious_questions")]]
    await query.edit_message_text(
        "📖 قريبا: تحديات الآيات القرآنية",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def collect_thikr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # زر الجمع رمزي لأن الإضافة إلى الإحصائيات تمت بالفعل عند الزيارة
    query = update.callback_query
    await query.answer()
    await query.edit_message_reply_markup(reply_markup=None)

async def menu_athkar_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await athkar_menu_inline(update, context)

async def coming_soon_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✨ قريباً")

# === ربط الأوامر والمعالجات ===

def build_application() -> Application:
    app = Application.builder().token(TOKEN).build()

    # أوامر نصية
    app.add_handler(CommandHandler("start", start))

    # القوائم الرئيسية
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex("^📚 أسئلة دينية$"), religious_questions))
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex("^📿 الأذكار$"), menu_athkar_text))
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex("^📊 إحصائياتي$"), statistics))
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex("^🔄 إعادة تعيين التقدم$"), reset_progress))

    # عناصر غير مفعلة بعد
    for label in [
        "📖 مكتبة المعرفة الإسلامية",
        "🏅 الإنجازات والشارات",
        "🤝 التفاعل الاجتماعي",
        "🎨 المحتوى المرئي والسمعي",
        "🌍 مواقيت الصلاة والمناسبات",
        "🎯 التحديات اليومية",
        "🤖 الذكاء الاصطناعي المساعد",
    ]:
        app.add_handler(MessageHandler(filters.TEXT & filters.Regex(f"^{label}$"), coming_soon_text))

    # أزرار ردود الأفعال (CallbackQuery)
    app.add_handler(CallbackQueryHandler(religious_questions, pattern="^religious_questions$"))
    app.add_handler(CallbackQueryHandler(start_general_quiz, pattern="^start_general_quiz$"))
    app.add_handler(CallbackQueryHandler(start_quran_challenge, pattern="^start_quran_challenge$"))
    app.add_handler(CallbackQueryHandler(handle_answer, pattern="^answer_"))
    app.add_handler(CallbackQueryHandler(next_question, pattern="^next_question$"))
    app.add_handler(CallbackQueryHandler(restart_quiz, pattern="^restart_quiz$"))
    app.add_handler(CallbackQueryHandler(back_to_main, pattern="^back_to_main$"))

    # الأذكار
    app.add_handler(CallbackQueryHandler(athkar_menu_inline, pattern="^athkar_menu_inline$"))
    app.add_handler(CallbackQueryHandler(explore_athkar_map, pattern="^explore_map$"))
    app.add_handler(CallbackQueryHandler(visit_mountains, pattern="^visit_mountains$"))
    app.add_handler(CallbackQueryHandler(visit_sea, pattern="^visit_sea$"))
    app.add_handler(CallbackQueryHandler(visit_forest, pattern="^visit_forest$"))
    app.add_handler(CallbackQueryHandler(visit_desert, pattern="^visit_desert$"))
    app.add_handler(CallbackQueryHandler(visit_caves, pattern="^visit_caves$"))
    app.add_handler(CallbackQueryHandler(visit_oasis, pattern="^visit_oasis$"))
    app.add_handler(CallbackQueryHandler(collect_thikr, pattern="^collect_"))
    app.add_handler(CallbackQueryHandler(thikr_battle, pattern="^thikr_battle$"))
    app.add_handler(CallbackQueryHandler(handle_battle_answer, pattern="^battle_"))
    app.add_handler(CallbackQueryHandler(my_collection, pattern="^my_collection$"))
    app.add_handler(CallbackQueryHandler(athkar_stats, pattern="^athkar_stats$"))
    app.add_handler(CallbackQueryHandler(leaderboard, pattern="^leaderboard$"))

    return app

if __name__ == "__main__":
    # تشغيل البوت بالاستطلاع
    application = build_application()
    application.run_polling(close_loop=False)