import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from config import DB_PATH


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER UNIQUE NOT NULL,
    username TEXT,
    first_name TEXT,
    level TEXT CHECK(level IN ('newbie', 'known')),
    consent_at TEXT,
    state TEXT NOT NULL DEFAULT 'START',
    pzm INTEGER NOT NULL DEFAULT 0,
    knowledge_crystals INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    final_test_passed INTEGER NOT NULL DEFAULT 0,
    prizm_address TEXT
    last_active_at TEXT,
    daily_bonus_streak INTEGER NOT NULL DEFAULT 0,
    last_daily_bonus TEXT,
    ton_wallet TEXT,
    invited_by INTEGER,
    referral_code TEXT,
    referrals_count INTEGER NOT NULL DEFAULT 0,
    captcha_passed INTEGER NOT NULL DEFAULT 0,
    welcome_bonus_claimed INTEGER NOT NULL DEFAULT 0,
    facts_completed TEXT DEFAULT ''  
);


CREATE TABLE IF NOT EXISTS fact_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    fact_id TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, fact_id)
);

CREATE TABLE IF NOT EXISTS pzm_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS quest_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    step_code TEXT NOT NULL,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, step_code)
);

CREATE TABLE IF NOT EXISTS badges (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_badges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    badge_code TEXT NOT NULL,
    awarded_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, badge_code)
);

CREATE TABLE IF NOT EXISTS rewards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    code TEXT NOT NULL,
    reward_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_manual',
    wallet_address TEXT,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, code)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER,
    action TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS myth_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    myth_id TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, myth_id)
);

CREATE TABLE IF NOT EXISTS word_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    word_id TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, word_id)
);

CREATE TABLE IF NOT EXISTS fact10_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    fact_id INTEGER NOT NULL,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(tg_id, fact_id)
);
"""

BADGES_SEED = [
    ("facts_master", "📚 Ученик Prizm"),
    ("security_keeper", "🔐 Хранитель безопасности"),
    ("quest_graduate", "🎓 Выпускник квеста"),
    ("myth_master", "🎭 Разоблачитель мифов"),
    ("word_master", "🧠 Эрудит Prizm"),
    ("researcher_prizm", "🔷 Исследователь Prizm"),
]


def seed_badges(conn):
    """Засеивает таблицу badges, если она пуста."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS badges (
            code TEXT PRIMARY KEY,
            title TEXT NOT NULL
        );
    """)
    
    row = conn.execute("SELECT COUNT(*) FROM badges").fetchone()
    if row[0] == 0:
        for code, title in BADGES_SEED:
            conn.execute(
                "INSERT INTO badges (code, title) VALUES (?, ?)",
                (code, title)
            )


def get_connection():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)

        # Таблица для этапов нового Квеста (не путать со старым quest_progress!)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS quest_steps_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id INTEGER NOT NULL,
                step_id INTEGER NOT NULL,
                completed_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(tg_id, step_id)
            )
        """)

        # Таблица для отметки прочтения важного примечания Квеста
        conn.execute("""
            CREATE TABLE IF NOT EXISTS quest_warning_read (
                tg_id INTEGER PRIMARY KEY,
                read_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        #Таблица будет хранить всех, кто дошёл до этапа активации. Её можно будет выгрузить в Excel"
        conn.execute("""
            CREATE TABLE IF NOT EXISTS quest_participants (
                tg_id INTEGER PRIMARY KEY,
                username TEXT,
                prizm_wallet TEXT,
                ton_wallet TEXT,
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)

        # Добавляем новые колонки для старых баз
        new_columns = [
            "ALTER TABLE users ADD COLUMN last_active_at TEXT",
            "ALTER TABLE users ADD COLUMN daily_bonus_streak INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN last_daily_bonus TEXT",
            "ALTER TABLE users ADD COLUMN ton_wallet TEXT",
            "ALTER TABLE users ADD COLUMN invited_by INTEGER",
            "ALTER TABLE users ADD COLUMN referral_code TEXT",
            "ALTER TABLE users ADD COLUMN referrals_count INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN captcha_passed INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN welcome_bonus_claimed INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN pzm INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN knowledge_crystals INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN prizm_address TEXT",
            "ALTER TABLE users ADD COLUMN prizm_pubkey TEXT",
            "ALTER TABLE quest_participants ADD COLUMN prizm_platform TEXT", 
        ]

        for sql in new_columns:
            try:
                conn.execute(sql)
            except Exception:
                pass

        # Засеиваем таблицу badges
        seed_badges(conn)

        conn.commit()
    finally:
        conn.close()


def get_or_create_user(tg_id, username=None, first_name=None):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO users (tg_id, username, first_name)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                updated_at = datetime('now')
            """,
            (tg_id, username, first_name),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def set_level(tg_id, level):
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE users
            SET level = ?,
                state = 'MENU',
                consent_at = COALESCE(consent_at, datetime('now')),
                updated_at = datetime('now')
            WHERE tg_id = ?
            """,
            (level, tg_id),
        )
        conn.commit()
    finally:
        conn.close()


def set_captcha_passed(tg_id):
    """Отмечаем, что пользователь прошёл капчу."""
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE users
            SET captcha_passed = 1,
                updated_at = datetime('now')
            WHERE tg_id = ?
            """,
            (tg_id,),
        )
        conn.commit()
    finally:
        conn.close()


def mark_welcome_bonus_claimed(tg_id):
    """Отмечаем, что пользователь получил приветственный бонус."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET welcome_bonus_claimed = 1 WHERE tg_id = ?",
            (tg_id,),
        )
        conn.commit()
    finally:
        conn.close()


def can_claim_daily_bonus(tg_id):
    """
    Проверяет, можно ли получить Daily Bonus (сброс в 00:00).
    Возвращает (can_claim: bool, time_left: str или None)
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT last_daily_bonus FROM users WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        
        if not row or not row["last_daily_bonus"]:
            return True, None
        
        last_date = datetime.fromisoformat(row["last_daily_bonus"]).date()
        today = datetime.now().date()
        
        if last_date < today:
            return True, None
        else:
            now = datetime.now()
            midnight = datetime.combine(today + timedelta(days=1), datetime.min.time())
            time_left = midnight - now
            
            hours = int(time_left.total_seconds() // 3600)
            minutes = int((time_left.total_seconds() % 3600) // 60)
            
            return False, f"{hours}ч {minutes}мин"
    finally:
        conn.close()


def claim_daily_bonus(tg_id):
    """Начисляет Daily Bonus и обновляет streak."""
    conn = get_connection()
    try:
        # Получаем текущий streak
        row = conn.execute(
            "SELECT daily_bonus_streak, last_daily_bonus FROM users WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        
        current_streak = row["daily_bonus_streak"] if row else 0
        last_time_str = row["last_daily_bonus"] if row else None
        
        # Проверяем, был ли бонус вчера (для увеличения streak)
        if last_time_str:
            last_time = datetime.fromisoformat(last_time_str)
            now = datetime.now()
            diff = now - last_time
            
            # Если прошло меньше 48 часов (т.е. не пропустил день)
            if diff.total_seconds() < 172800:  # 48 часов
                new_streak = current_streak + 1
            else:
                # Пропустил день - сбрасываем streak
                new_streak = 1
        else:
            new_streak = 1
        
        # Обновляем данные
        conn.execute(
            """
            UPDATE users
            SET daily_bonus_streak = ?,
                last_daily_bonus = datetime('now'),
                pzm = pzm + 1,
                updated_at = datetime('now')
            WHERE tg_id = ?
            """,
            (new_streak, tg_id),
        )
        
        # Записываем в ledger
        conn.execute(
            "INSERT INTO pzm_ledger (tg_id, amount, reason) VALUES (?, ?, ?)",
            (tg_id, 1, "daily_bonus"),
        )
        
        conn.commit()
        return new_streak
    finally:
        conn.close()        


def is_fact_done(tg_id, fact_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM fact_progress WHERE tg_id = ? AND fact_id = ?",
            (tg_id, fact_id),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_fact_done(tg_id, fact_id, is_correct):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO fact_progress (tg_id, fact_id, is_correct)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id, fact_id) DO UPDATE SET
                is_correct = excluded.is_correct,
                completed_at = datetime('now')
            """,
            (tg_id, fact_id, int(is_correct)),
        )
        conn.commit()
    finally:
        conn.close()


def count_done_facts(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM fact_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        return row["cnt"]
    finally:
        conn.close()


def is_step_done(tg_id, step_code):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM quest_progress WHERE tg_id = ? AND step_code = ?",
            (tg_id, step_code),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_step_done(tg_id, step_code):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO quest_progress (tg_id, step_code) VALUES (?, ?)",
            (tg_id, step_code),
        )
        conn.commit()
    finally:
        conn.close()


def award_badge_once(tg_id, badge_code):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO user_badges (tg_id, badge_code) VALUES (?, ?)",
            (tg_id, badge_code),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_badge_title(badge_code):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT title FROM badges WHERE code = ?", (badge_code,)
        ).fetchone()
        return row["title"] if row else badge_code
    finally:
        conn.close()


def get_user_badges(tg_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT b.title
            FROM user_badges ub
            JOIN badges b ON b.code = ub.badge_code
            WHERE ub.tg_id = ?
            ORDER BY ub.awarded_at
            """,
            (tg_id,),
        ).fetchall()
        return [row["title"] for row in rows]
    finally:
        conn.close()


def is_myth_done(tg_id, myth_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM myth_progress WHERE tg_id = ? AND myth_id = ?",
            (tg_id, myth_id),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_myth_done(tg_id, myth_id, is_correct):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO myth_progress (tg_id, myth_id, is_correct)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id, myth_id) DO UPDATE SET
                is_correct = excluded.is_correct,
                completed_at = datetime('now')
            """,
            (tg_id, myth_id, int(is_correct)),
        )
        conn.commit()
    finally:
        conn.close()


def count_done_myths(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM myth_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        return row["cnt"]
    finally:
        conn.close()


def is_word_done(tg_id, word_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM word_progress WHERE tg_id = ? AND word_id = ?",
            (tg_id, word_id),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_word_done(tg_id, word_id, is_correct):
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO word_progress (tg_id, word_id, is_correct)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id, word_id) DO UPDATE SET
                is_correct = excluded.is_correct,
                completed_at = datetime('now')
            """,
            (tg_id, word_id, int(is_correct)),
        )
        conn.commit()
    finally:
        conn.close()


def count_done_words(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM word_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        return row["cnt"]
    finally:
        conn.close()


def add_pzm(tg_id, amount, reason):
    """Начислить PZM на баланс и записать в ledger."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET pzm = pzm + ?, updated_at = datetime('now') WHERE tg_id = ?",
            (amount, tg_id)
        )
        conn.execute(
            "INSERT INTO pzm_ledger (tg_id, amount, reason) VALUES (?, ?, ?)",
            (tg_id, amount, reason)
        )
        conn.commit()
    finally:
        conn.close()


def set_final_test_passed(tg_id):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET final_test_passed = 1 WHERE tg_id = ?",
            (tg_id,),
        )
        conn.commit()
    finally:
        conn.close()


def is_final_test_passed(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT final_test_passed FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return row["final_test_passed"] == 1 if row else False
    finally:
        conn.close()


def set_prizm_address(tg_id, address):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET prizm_address = ? WHERE tg_id = ?",
            (address, tg_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_prizm_address(tg_id):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT prizm_address FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return row["prizm_address"] if row else None
    finally:
        conn.close()


def reset_user_progress(tg_id):
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE users SET
                pzm = 0,
                knowledge_crystals = 0,
                final_test_passed = 0,
                prizm_address = NULL,
                captcha_passed = 0,
                welcome_bonus_claimed = 0,
                level = NULL,
                state = 'START',
                consent_at = NULL,
                daily_bonus_streak = 0,
                last_daily_bonus = NULL,
                updated_at = datetime('now')
            WHERE tg_id = ?""",
            (tg_id,),            
        )
        # Удаляем все записи о пройденном контенте
        conn.execute("DELETE FROM fact_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM quest_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM myth_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM word_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM user_badges WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM pzm_ledger WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM fact10_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM quest_steps_progress WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM quest_warning_read WHERE tg_id = ?", (tg_id,))
        conn.execute("UPDATE users SET prizm_address = NULL, prizm_pubkey = NULL WHERE tg_id = ?", (tg_id,))
        conn.execute("DELETE FROM quest_participants WHERE tg_id = ?", (tg_id,))
        conn.commit()
    finally:
        conn.close()


        # === АДМИН-КОМАНДЫ И СТАТИСТИКА ===

def create_reward_claim(tg_id, code, reward_type, wallet_address, status="pending_manual"):
    """Создать заявку на награду"""
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO rewards (tg_id, code, reward_type, status, wallet_address)
               VALUES (?, ?, ?, ?, ?)""",
            (tg_id, code, reward_type, status, wallet_address),
        )
        conn.commit()
    finally:
        conn.close()


def get_pending_claims():
    """Получить все заявки со статусом pending_manual"""
    conn = get_connection()
    try:
        cursor = conn.execute(
            """SELECT r.*, u.username, u.first_name 
               FROM rewards r
               JOIN users u ON r.tg_id = u.tg_id
               WHERE r.status = 'pending_manual'
               ORDER BY r.created_at DESC""",
        )
        return cursor.fetchall()
    finally:
        conn.close()


def mark_reward_paid(tg_id, code):
    """Отметить выплату как выполненную"""
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE rewards 
               SET status = 'paid', updated_at = datetime('now')
               WHERE tg_id = ? AND code = ?""",
            (tg_id, code),
        )
        conn.commit()
    finally:
        conn.close()


def get_user_full_info(tg_id):
    """Полная информация о пользователе"""
    conn = get_connection()
    try:
        # Основная информация
        user = conn.execute(
            "SELECT * FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        
        if not user:
            return None
        
        info = dict(user)
        
        # Прогресс по фактам
        facts = conn.execute(
            "SELECT COUNT(*) as total, SUM(is_correct) as correct FROM fact_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        info["facts_total"] = facts["total"]
        info["facts_correct"] = facts["correct"] or 0
        
        # Прогресс по квесту
        quest = conn.execute(
            "SELECT COUNT(*) as completed FROM quest_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        info["quest_completed"] = quest["completed"]
        
        # Прогресс по мифам
        myths = conn.execute(
            "SELECT COUNT(*) as total, SUM(is_correct) as correct FROM myth_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        info["myths_total"] = myths["total"]
        info["myths_correct"] = myths["correct"] or 0
        
        # Прогресс по словам
        words = conn.execute(
            "SELECT COUNT(*) as total, SUM(is_correct) as correct FROM word_progress WHERE tg_id = ?",
            (tg_id,),
        ).fetchone()
        info["words_total"] = words["total"]
        info["words_correct"] = words["correct"] or 0
        
        # Бейджи
        badges = conn.execute(
            "SELECT badge_code FROM user_badges WHERE tg_id = ?",
            (tg_id,),
        ).fetchall()
        info["badges"] = [b["badge_code"] for b in badges]
        
        # Награды
        rewards = conn.execute(
            "SELECT * FROM rewards WHERE tg_id = ? ORDER BY created_at DESC",
            (tg_id,),
        ).fetchall()
        info["rewards"] = [dict(r) for r in rewards]
        
        # Кто пригласил
        if info.get("invited_by"):
            inviter = conn.execute(
                "SELECT username, first_name FROM users WHERE tg_id = ?",
                (info["invited_by"],),
            ).fetchone()
            info["inviter_username"] = inviter["username"] if inviter else None
            info["inviter_name"] = inviter["first_name"] if inviter else None
        
        # Сколько пригласил
        referrals = conn.execute(
            "SELECT COUNT(*) as count FROM users WHERE invited_by = ?",
            (tg_id,),
        ).fetchone()
        info["referrals_count_actual"] = referrals["count"]
        
        return info
    finally:
        conn.close()


def get_stats():
    """Общая статистика бота"""
    conn = get_connection()
    try:
        stats = {}
        
        # Всего пользователей
        stats["total_users"] = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        
        # Активные за 7 дней
        stats["active_7d"] = conn.execute(
            "SELECT COUNT(*) FROM users WHERE last_active_at >= datetime('now', '-7 days')"
        ).fetchone()[0]
        
        # Активные за 30 дней
        stats["active_30d"] = conn.execute(
            "SELECT COUNT(*) FROM users WHERE last_active_at >= datetime('now', '-30 days')"
        ).fetchone()[0]
        
        # Прошли квест (хотя бы 1 шаг)
        stats["quest_started"] = conn.execute(
            "SELECT COUNT(DISTINCT tg_id) FROM quest_progress"
        ).fetchone()[0]
        
        # Прошли финальный тест
        stats["test_passed"] = conn.execute(
            "SELECT COUNT(*) FROM users WHERE final_test_passed = 1"
        ).fetchone()[0]
        
        # Запросили награду
        stats["reward_claimed"] = conn.execute(
            "SELECT COUNT(DISTINCT tg_id) FROM rewards"
        ).fetchone()[0]
        
        # Получили выплату
        stats["reward_paid"] = conn.execute(
            "SELECT COUNT(DISTINCT tg_id) FROM rewards WHERE status = 'paid'"
        ).fetchone()[0]
        
        # Ожидают выплаты
        stats["reward_pending"] = conn.execute(
            "SELECT COUNT(DISTINCT tg_id) FROM rewards WHERE status = 'pending_manual'"
        ).fetchone()[0]
        
        return stats
    finally:
        conn.close()


def get_all_users_tg_ids():
    """Получить все ID пользователей (для рассылки)"""
    conn = get_connection()
    try:
        cursor = conn.execute("SELECT tg_id FROM users")
        return [row["tg_id"] for row in cursor.fetchall()]
    finally:
        conn.close()


def get_users_by_filter(filter_type):
    """Получить пользователей по фильтру для рассылки"""
    conn = get_connection()
    try:
        if filter_type == "active":
            # Активные за 30 дней
            cursor = conn.execute(
                "SELECT tg_id FROM users WHERE last_active_at >= datetime('now', '-30 days')"
            )
        elif filter_type == "quest_done":
            # Прошли квест (хотя бы 1 шаг)
            cursor = conn.execute(
                "SELECT DISTINCT tg_id FROM quest_progress"
            )
        elif filter_type == "quest_not_done":
            # Не прошли квест
            cursor = conn.execute(
                """SELECT tg_id FROM users 
                   WHERE tg_id NOT IN (SELECT DISTINCT tg_id FROM quest_progress)"""
            )
        elif filter_type == "inactive":
            # Не заходили 7+ дней
            cursor = conn.execute(
                """SELECT tg_id FROM users 
                   WHERE last_active_at < datetime('now', '-7 days') 
                   OR last_active_at IS NULL"""
            )
        else:
            # Все пользователи
            cursor = conn.execute("SELECT tg_id FROM users")
        
        return [row["tg_id"] for row in cursor.fetchall()]
    finally:
        conn.close()


def update_last_active(tg_id):
    """Обновить время последней активности"""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET last_active_at = datetime('now') WHERE tg_id = ?",
            (tg_id,),
        )
        conn.commit()
    finally:
        conn.close()


def export_to_csv():
    """Экспорт всех данных в CSV формат"""
    conn = get_connection()
    try:
        # Пользователи
        users = conn.execute("SELECT * FROM users").fetchall()
        
        # Формируем CSV
        import csv
        import io
        
        output = io.StringIO()
        
        # Пользователи
        output.write("=== USERS ===\n")
        if users:
            writer = csv.DictWriter(output, fieldnames=users[0].keys())
            writer.writeheader()
            for user in users:
                writer.writerow(dict(user))
        
        output.write("\n=== REWARDS ===\n")
        rewards = conn.execute("SELECT * FROM rewards").fetchall()
        if rewards:
            writer = csv.DictWriter(output, fieldnames=rewards[0].keys())
            writer.writeheader()
            for reward in rewards:
                writer.writerow(dict(reward))
        
        output.write("\n=== USER_BADGES ===\n")
        badges = conn.execute("SELECT * FROM user_badges").fetchall()
        if badges:
            writer = csv.DictWriter(output, fieldnames=badges[0].keys())
            writer.writeheader()
            for badge in badges:
                writer.writerow(dict(badge))
        
        return output.getvalue()
    finally:
        conn.close()


        # ========== ЧАТЫ ОПОВЕЩЕНИЙ ==========

def init_alert_chats():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS alert_chats (
                chat_id INTEGER PRIMARY KEY,
                title TEXT,
                chat_type TEXT,
                trades_on INTEGER DEFAULT 1,
                min_volume_pzm REAL DEFAULT 0,
                added_at TEXT
            )""")      

        con.execute("""CREATE TABLE IF NOT EXISTS user_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT DEFAULT (datetime('now')),
            user_id INTEGER, username TEXT, first_name TEXT, last_name TEXT,
            chat_id INTEGER, action TEXT, details TEXT)""")

        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN image_file_id TEXT")
        except sqlite3.OperationalError:
            pass  # колонка уже есть

        try:
           con.execute("ALTER TABLE alert_chats ADD COLUMN thread_id INTEGER")
        except sqlite3.OperationalError:
            pass

        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN trade_filter TEXT DEFAULT 'all'")
        except sqlite3.OperationalError:
            pass

        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN thread_title TEXT")
        except sqlite3.OperationalError:
            pass        

        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN holders_mode TEXT DEFAULT '50'")
        except sqlite3.OperationalError:
            pass

        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN autoclean INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        try:
            con.execute("ALTER TABLE alert_chats ADD COLUMN last_alert_msg_id INTEGER")
        except sqlite3.OperationalError:
            pass        

        con.execute("""CREATE TABLE IF NOT EXISTS market_last (
            chat_id INTEGER, thread_id INTEGER DEFAULT 0, msg_id INTEGER,
            PRIMARY KEY (chat_id, thread_id))""")  


def market_last_get(chat_id, thread_id=0):
    with sqlite3.connect(DB_PATH) as con:
        r = con.execute("SELECT msg_id FROM market_last WHERE chat_id=? AND thread_id=?",
                        (chat_id, thread_id)).fetchone()
        return r[0] if r else None


def market_last_set(chat_id, thread_id, msg_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""INSERT INTO market_last (chat_id, thread_id, msg_id)
                       VALUES (?, ?, ?)
                       ON CONFLICT(chat_id, thread_id)
                       DO UPDATE SET msg_id=excluded.msg_id""",
                    (chat_id, thread_id, msg_id))
        

def alert_set_thread(chat_id, thread_id, title=None):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET thread_id=?, thread_title=? WHERE chat_id=?",
                    (thread_id, title, chat_id))


def alert_set_thread_title(chat_id, title):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET thread_title=? WHERE chat_id=?", (title, chat_id))


def alert_reset_thread(chat_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET thread_id=NULL, thread_title=NULL WHERE chat_id=?",
                    (chat_id,))


def alert_upsert(chat_id, title, chat_type, trades_on=1):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            INSERT INTO alert_chats (chat_id, title, chat_type, trades_on, added_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title""",
            (chat_id, title, chat_type, trades_on))


def alert_remove(chat_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("DELETE FROM alert_chats WHERE chat_id=?", (chat_id,))


def log_activity(user_id, username, first_name, last_name, chat_id, action, details=None):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""INSERT INTO user_activity
            (user_id, username, first_name, last_name, chat_id, action, details)
            VALUES (?,?,?,?,?,?,?)""",
            (user_id, username, first_name, last_name, chat_id, action, details))


def activity_recent(limit=100, uid=None, uname=None):
    with sqlite3.connect(DB_PATH) as con:
        if uid is not None or uname is not None:
            return con.execute(
                "SELECT ts, user_id, username, first_name, chat_id, action, details "
                "FROM user_activity WHERE user_id=? OR username LIKE ? "
                "ORDER BY id DESC LIMIT ?", (uid or -1, f"%{uname or ''}%", limit)).fetchall()
        return con.execute(
            "SELECT ts, user_id, username, first_name, chat_id, action, details "
            "FROM user_activity ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def alert_get(chat_id):
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM alert_chats WHERE chat_id=?", (chat_id,)).fetchone()
    return dict(row) if row else None


def alert_get_enabled():
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM alert_chats WHERE trades_on=1").fetchall()
    return [dict(r) for r in rows]


def alert_toggle(chat_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET trades_on = 1 - trades_on WHERE chat_id=?", (chat_id,))


def alert_set_min(chat_id, value):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET min_volume_pzm=? WHERE chat_id=?", (value, chat_id))


def alert_set_image(chat_id, file_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET image_file_id=? WHERE chat_id=?", (file_id, chat_id))


def alert_reset_image(chat_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET image_file_id=NULL WHERE chat_id=?", (chat_id,))


def alert_set_filter(chat_id, value):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET trade_filter=? WHERE chat_id=?", (value, chat_id))


def alert_set_holders_mode(chat_id, mode):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET holders_mode=? WHERE chat_id=?", (mode, chat_id))        


def alert_get_all():
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM alert_chats").fetchall()
    return [dict(r) for r in rows]


def alert_set_autoclean(chat_id, on):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET autoclean=? WHERE chat_id=?",
                    (1 if on else 0, chat_id))


def alert_set_last_msg(chat_id, msg_id):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE alert_chats SET last_alert_msg_id=? WHERE chat_id=?",
                    (msg_id, chat_id))


# ==== ЖУРНАЛ СДЕЛОК И СНАПШОТЫ КУРСА ====
def init_trades():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts INTEGER, is_buy INTEGER, pzm_amount REAL,
                other_sym TEXT, other_amount REAL,
                usd_value REAL, event_id TEXT UNIQUE)""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_trades_ts ON trades(ts)")
        con.execute("""
            CREATE TABLE IF NOT EXISTS rate_snapshots (
                ts INTEGER PRIMARY KEY, pzm_usd REAL, ton_usd REAL)""")


def trade_log(ts, is_buy, pzm_amount, other_sym, other_amount, usd_value, event_id=""):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("INSERT OR IGNORE INTO trades(ts,is_buy,pzm_amount,other_sym,"
                    "other_amount,usd_value,event_id) VALUES (?,?,?,?,?,?,?)",
                    (ts, 1 if is_buy else 0, pzm_amount, other_sym,
                     other_amount, usd_value, event_id))


def trades_since(ts_from, side="all"):
    q = "SELECT ts,is_buy,pzm_amount,usd_value FROM trades WHERE ts>=?"
    if side == "buys":
        q += " AND is_buy=1"
    elif side == "sells":
        q += " AND is_buy=0"
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(q, (ts_from,)).fetchall()


def rate_snapshot_put(ts, pzm_usd, ton_usd):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("INSERT OR REPLACE INTO rate_snapshots(ts,pzm_usd,ton_usd) VALUES (?,?,?)",
                    (ts, pzm_usd, ton_usd))


def rate_snapshot_near(ts_target, tol=7200):
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(
            "SELECT ts,pzm_usd FROM rate_snapshots WHERE ABS(ts-?)<=? "
            "ORDER BY ABS(ts-?) LIMIT 1", (ts_target, tol, ts_target)).fetchone()


def rate_snapshot_oldest():
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(
            "SELECT ts,pzm_usd FROM rate_snapshots ORDER BY ts LIMIT 1").fetchone()


def snapshots_since(ts0):
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(
            "SELECT ts, pzm_usd FROM rate_snapshots WHERE ts>=? ORDER BY ts",
            (ts0,)).fetchall()


def snapshots_full_since(ts0):
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(
            "SELECT ts, pzm_usd, ton_usd FROM rate_snapshots WHERE ts>=? ORDER BY ts",
            (ts0,)).fetchall()            


def gram_series_since(ts0):
    """Исторический курс PZM в GRAM из самих сделок пула."""
    with sqlite3.connect(DB_PATH) as con:
        return con.execute(
            "SELECT ts, other_amount*1.0/pzm_amount FROM trades "
            "WHERE other_sym='GRAM' AND pzm_amount>0 AND other_amount>0 AND ts>=? "
            "ORDER BY ts", (ts0,)).fetchall()


# ==============================================================================
# КРИСТАЛЛЫ ЗНАНИЯ (счётчик прогресса 0-10)
# ==============================================================================

def get_knowledge_crystals(tg_id):
    """Получить количество Кристаллов Знания."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT knowledge_crystals FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


def add_knowledge_crystal(tg_id):
    """Начислить 1 Кристалл Знания."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET knowledge_crystals = knowledge_crystals + 1, updated_at = datetime('now') WHERE tg_id = ?",
            (tg_id,)
        )
        conn.commit()
    finally:
        conn.close()


def get_pzm_balance(tg_id):
    """Получить баланс PZM."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT pzm FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


# ==============================================================================
# РАБОТА С 10 ФАКТАМИ О PRIZM
# ==============================================================================

def get_facts10_completed(tg_id):
    """Список id пройденных фактов (1-10)."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT fact_id FROM fact10_progress WHERE tg_id = ?", (tg_id,)
        )
        return [row[0] for row in cursor.fetchall()]
    finally:
        conn.close()


def mark_fact10_completed(tg_id, fact_id):
    """Отметить факт пройденным."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO fact10_progress (tg_id, fact_id) VALUES (?, ?)",
            (tg_id, fact_id)
        )
        conn.commit()
    finally:
        conn.close()


def is_fact10_completed(tg_id, fact_id):
    """Пройден ли конкретный факт."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM fact10_progress WHERE tg_id = ? AND fact_id = ?",
            (tg_id, fact_id)
        )
        return cursor.fetchone() is not None
    finally:
        conn.close()


def reward_fact10(tg_id, fact_id):
    """Начислить награду за факт: 1 Кристалл Знания + 10 PZM."""
    add_knowledge_crystal(tg_id)
    add_pzm(tg_id, 10, f"fact10_{fact_id}")


def is_fact10_pzm_rewarded(tg_id, fact_id):
    """Проверить, начислены ли PZM за факт."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM pzm_ledger WHERE tg_id = ? AND reason = ?",
            (tg_id, f"fact10_{fact_id}")
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def is_quest_step_completed(tg_id, step_id):
    """Проверить, пройден ли этап квеста."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM quest_steps_progress WHERE tg_id = ? AND step_id = ?",
            (tg_id, step_id)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_quest_step_completed(tg_id, step_id):
    """Отметить этап квеста как пройденный."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO quest_steps_progress (tg_id, step_id, completed_at) VALUES (?, ?, datetime('now'))",
            (tg_id, step_id)
        )
        conn.commit()
    finally:
        conn.close()


def is_quest_warning_read(tg_id):
    """Проверить, прочитал ли пользователь важное примечание."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM quest_warning_read WHERE tg_id = ?",
            (tg_id,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_quest_warning_read(tg_id):
    """Отметить, что пользователь прочитал важное примечание."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO quest_warning_read (tg_id, read_at) VALUES (?, datetime('now'))",
            (tg_id,)
        )
        conn.commit()
    finally:
        conn.close()


def save_prizm_data(tg_id, address, pubkey):
    """Сохранить адрес и публичный ключ PRIZM."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET prizm_address = ?, prizm_pubkey = ? WHERE tg_id = ?",
            (address, pubkey, tg_id)
        )
        conn.commit()
    finally:
        conn.close()


def save_ton_wallet(tg_id, ton_wallet):
    """Сохранить TON-кошелёк пользователя."""
    conn = get_connection()
    try:
        conn.execute("UPDATE users SET ton_wallet = ? WHERE tg_id = ?", (ton_wallet, tg_id))
        conn.commit()
    finally:
        conn.close()


def save_quest_participant(tg_id, username, prizm_wallet=None, ton_wallet=None, platform=None):
    """Сохранить или обновить данные участника квеста."""
    conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO quest_participants (tg_id, username, prizm_wallet, ton_wallet, prizm_platform, updated_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                prizm_wallet = COALESCE(excluded.prizm_wallet, quest_participants.prizm_wallet),
                ton_wallet = COALESCE(excluded.ton_wallet, quest_participants.ton_wallet),
                prizm_platform = COALESCE(excluded.prizm_platform, quest_participants.prizm_platform),
                updated_at = datetime('now')
        """, (tg_id, username, prizm_wallet, ton_wallet, platform))
        conn.commit()
    finally:
        conn.close()


def get_quest_participant(tg_id):
    """Получить данные участника: (prizm_wallet, prizm_platform, ton_wallet)."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT prizm_wallet, prizm_platform, ton_wallet FROM quest_participants WHERE tg_id = ?",
            (tg_id,)
        ).fetchone()
        return row
    finally:
        conn.close()


# ==============================================================================
# НАЗВАНИЯ БЕЙДЖЕЙ
# ==============================================================================

BADGE_TITLES = {
    "facts_master": "📚 Ученик Prizm",
    "security_keeper": "🔐 Хранитель безопасности",
    "quest_graduate": "🎓 Выпускник квеста",
    "myth_master": "🎭 Разоблачитель мифов",
    "word_master": "🧠 Эрудит Prizm",
    "researcher_prizm": "🔷 Исследователь Prizm",
}

