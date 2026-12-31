import logging
import re

import random 

import telebot
import os
import tempfile
from telebot import types

from config import BOT_TOKEN, ADMIN_TG_IDS, BOT_PRIZM_ADDRESS
import db
from content import facts_10
from content import quest_intro
from content import quest_steps


from keyboards import (
    level_kb,
    main_menu_kb,
    fact_read_kb,
    quiz_kb,
    next_fact_kb,
    back_menu_kb,
    step_start_kb,
    quest_answer_kb,
    quest_next_kb,
    myths_kb,
    next_myth_kb,
    words_kb,
    next_word_kb,
    captcha_kb,
    welcome_kb,          # ← добавили
    pin_bot_kb,       # ← добавили
    pin_done_kb,      # ← добавили
    daily_bonus_instruction_kb,   # ← добавили
    daily_bonus_main_kb,       # ← если используешь
    daily_bonus_claim_kb,      # ← добавили
    daily_bonus_wait_kb,       # ← добавили
    start_quest_kb,               # ← добавили
        # --- НОВЫЕ КЛАВИАТУРЫ ---
    main_menu_kb,
    academy_kb,
    instructions_kb,
    profile_kb,
    referrals_kb,
    achievements_kb,
    wallet_kb,
    buy_pzm_kb,
    airdrop_kb,
    daily_bonus_menu_kb,
    start_kb,
    help_kb,
    settings_kb,
    games_kb,
    back_menu_kb,
    fact_step_kb,
    fact_quiz_kb,
    fact_result_kb,
    quest_step_warning_kb,
    quest_step_choice_kb,
    quest_step_guide_kb,
    quest_step_seed_kb,
    quest_seed_warning_kb,
    quest_step_2_guide_kb,
    quest_tx_pending_kb,
    quest_tx_confirmed_kb,
    quest_step_3_guide_kb,
    quest_step3_intro_kb,
    quest_step4_intro_kb,
    quest_step4_guide_kb,
    quest_step5_intro_kb, 
    quest_step5_message_kb,
)
from texts import (
    DISCLAIMER,
    MAIN_MENU_TEXT,
    SEED_WARNING,
    HELP_TEXT,
    GAMES_SOON,
    NO_BADGES_TEXT,
    FACTS_ALL_DONE,
    QUEST_ALL_DONE_TEXT,
    QUEST_FINISHED_TEXT,
    UNKNOWN_TEXT,
    MYTHS_ALL_DONE,
    WORDS_ALL_DONE,
    CAPTCHA_TEXT,       # ← добавили
    CAPTCHA_SUCCESS_TEXT,  # ← добавили
    CAPTCHA_FAIL_TEXT,     # ← добавили
    WELCOME_TEXT,       # ← добавили
    PIN_BOT_TEXT,           # ← добавили
    PIN_INSTRUCTION_TEXT,   # ← добавили
    DAILY_BONUS_INTRO_TEXT,       # ← добавили
    DAILY_BONUS_RECEIVED_TEXT,    # ← добавили
    DAILY_BONUS_MENU_TEXT,
    REWARD_ALREADY_CLAIMED,
    # --- НОВЫЕ ТЕКСТЫ ---
    ACADEMY_TEXT,
    PROFILE_TEXT,
    WALLET_TEXT,
    BUY_TEXT,
    AIRDROP_TEXT,
    HELP_TEXT_NEW,
    SETTINGS_TEXT,
    GAMES_TEXT,
    START_TEXT,
    INSTRUCTIONS_TEXT,
    REFERRALS_TEXT,
    ACHIEVEMENTS_TEXT,
    BUY_INSTRUCTIONS_TEXT,
)    
from content.final_test import FINAL_TEST_QUESTIONS, PASSING_SCORE
from keyboards import (
    final_test_start_kb,
    final_test_answer_kb,
    final_test_next_kb,
    final_test_result_kb,
    final_test_retry_kb,
    back_menu_kb,
    achievements_kb,
    fact_review_step_kb,
    fact_review_result_kb,

)
from texts import (
    FINAL_TEST_INTRO,
    FINAL_TEST_PASS,
    REWARD_CLAIM_TEXT,
    REWARD_INVALID_ADDRESS,
)
from content.facts import FACTS
from content.quest import QUEST_STEPS
from content.myths import MYTHS
from content.words import WORDS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

db.init_db()

bot = telebot.TeleBot(BOT_TOKEN)


# Хранит прогресс теста для каждого пользователя: {tg_id: {'q_index': 0, 'score': 0}}
test_sessions = {}

# Хранит ID пользователей, которые сейчас должны отправить адрес кошелька
awaiting_prizm = set()


def is_admin(tg_id):
    return tg_id in ADMIN_TG_IDS


def looks_like_seed(text):
    if not text:
        return False
    words = re.findall(r"[A-Za-zА-Яа-яЁё]+", text)
    return len(words) in (12, 24)


def get_fact_by_id(fact_id):
    for fact in FACTS:
        if fact["id"] == fact_id:
            return fact
    return None


def find_next_fact(tg_id):
    for fact in FACTS:
        if not db.is_fact_done(tg_id, fact["id"]):
            return fact
    return None


def format_fact(fact):
    return (
        f"🔷 {fact['title']}\n\n"
        f"{fact['text']}\n\n"
        f"💡 Пример из жизни: {fact['life_example']}\n\n"
        f"❗️ Важно: {fact['important']}"
    )


def get_step_by_id(step_id):
    for step in QUEST_STEPS:
        if step["id"] == step_id:
            return step
    return None


def find_next_step(tg_id):
    for step in QUEST_STEPS:
        if not db.is_step_done(tg_id, step["id"]):
            return step
    return None


def get_myth_by_id(myth_id):
    for m in MYTHS:
        if m["id"] == myth_id:
            return m
    return None

def find_next_myth(tg_id):
    for m in MYTHS:
        if not db.is_myth_done(tg_id, m["id"]):
            return m
    return None

def get_word_by_id(word_id):
    for w in WORDS:
        if w["id"] == word_id:
            return w
    return None

def find_next_word(tg_id):
    for w in WORDS:
        if not db.is_word_done(tg_id, w["id"]):
            return w
    return None


def format_step(step):
    return f"🎯 {step['title']}\n\n{step['text']}"


def edit_or_send(call, text, markup):
    try:
        bot.edit_message_text(
            text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=markup,
            parse_mode="HTML",  # ← добавили
        )
    except Exception as exc:
        if "message is not modified" in str(exc):
            return
        bot.send_message(call.message.chat.id, text, reply_markup=markup, parse_mode="HTML")  # ← добавили


@bot.message_handler(commands=["start"])
def start(message):
    user = message.from_user
    db.get_or_create_user(user.id, user.username, user.first_name)
    
    user_data = db.get_user(user.id)
    if user_data and user_data.get("captcha_passed"):
        # Капча уже пройдена — показываем приветствие
        bot.send_message(
            message.chat.id,
            WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=welcome_kb(),
        )
    else:
        # Нужно пройти капчу
        send_captcha(message.chat.id)


@bot.message_handler(commands=["help"])
def help_command(message):
    user = message.from_user
    db.get_or_create_user(user.id, user.username, user.first_name)
    bot.send_message(
        message.chat.id,
        HELP_TEXT,
        parse_mode="HTML",  # ← добавили
        reply_markup=main_menu_kb(),
    )


@bot.message_handler(commands=["menu"])
def cmd_menu(message):
    """Главное меню (по команде /menu) — то же информативное сообщение."""
    text, markup = build_main_menu(message.from_user.id, message.from_user.first_name)
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=markup)


@bot.message_handler(commands=["test"])
def cmd_test(message):
    """Финальный тест пока в разработке."""
    bot.send_message(
        message.chat.id,
        "🚧 <b>Раздел в разработке</b>\n\nФинальный тест скоро откроется 🔔",
        parse_mode="HTML", reply_markup=back_menu_kb("menu:home")
    )


def get_level_text(level):
    """Преобразует уровень в красивый текст"""
    level_map = {
        "newbie": "новичок 🌱",
        "known": "уже знаком 🚀",
    }
    return level_map.get(level, "ещё не выбран")


@bot.message_handler(commands=["profile"])
def profile(message):
    user = message.from_user
    db.get_or_create_user(user.id, user.username, user.first_name)
    db.update_last_active(user.id)  # Обновляем время последней активности
    
    user_info = db.get_user_full_info(user.id)
    
    if not user_info:
        bot.send_message(message.chat.id, "❌ Ошибка получения данных.")
        return
    
    username = f"@{user.username}" if user.username else "не указан"
    
    # Дней в боте
    from datetime import datetime
    created = user_info.get('created_at')
    days_in_bot = "неизвестно"
    if created:
        try:
            created_dt = datetime.fromisoformat(created)
            days_in_bot = (datetime.now() - created_dt).days
        except:
            pass
    
    # Последний вход
    last_active = user_info.get('last_active_at') or "никогда"
    
    # Прогресс
    facts = f"{user_info.get('facts_correct', 0)}/{user_info.get('facts_total', 0)}"
    quest = user_info.get('quest_completed', 0)
    myths = f"{user_info.get('myths_correct', 0)}/{user_info.get('myths_total', 0)}"
    words = f"{user_info.get('words_correct', 0)}/{user_info.get('words_total', 0)}"
    test_passed = "✅" if user_info.get('final_test_passed') else "❌"
    
    # Бейджи
    badges = user_info.get('badges', [])
    badges_text = ", ".join(badges) if badges else "пока нет"
    
    # Награды
    rewards = user_info.get('rewards', [])
    if rewards:
        rewards_list = []
        for r in rewards:
            rewards_list.append(f"• {r['code']}: {r['status']}")
        rewards_text = "\n".join(rewards_list)
    else:
        rewards_text = "нет"
    
    # Рефералы
    inviter = user_info.get('inviter_username')
    inviter_text = f"@{inviter}" if inviter else "никто"
    referrals = user_info.get('referrals_count_actual', 0)
    
    text = (
        f"👤 **Ваш профиль**\n\n"
        f"📅 **Активность:**\n"
        f"• ID: `{user.id}`\n"
        f"• Имя: {user.first_name or 'без имени'}\n"
        f"• Username: {username}\n"
        f"• Дней в боте: {days_in_bot}\n"
        f"• Последний вход: {last_active}\n"
        f"• Daily Bonus серия: {user_info.get('daily_bonus_streak', 0)}\n\n"
        f" **Прогресс:**\n"
        f"• Факты: {facts}\n"
        f"• Квест шагов: {quest}\n"
        f"• Мифы: {myths}\n"
        f"• Слова: {words}\n"
        f"• Финальный тест: {test_passed}\n\n"
        f"💎 **Баланс:**\n"
        f"• Кристаллы: {user_info.get('crystals', 0)}\n\n"
        f"🏆 **Награды:**\n"
        f"• Бейджи: {badges_text}\n"
        f"• Нач. уровень: {get_level_text(user_info.get('level', 'newbie'))}\n"
        f"• Заявки на награду:\n{rewards_text}\n\n"
        f"👥 **Рефералы:**\n"
        f"• Пригласил: {inviter_text}\n"
        f"• Приглашено друзей: {referrals}\n\n"
        f"💳 **Кошельки:**\n"
        f"• PRIZM: {user_info.get('prizm_address') or 'не указан'}\n"
        f"• TON: {user_info.get('ton_wallet') or 'не указан'}"
    )
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_kb())


@bot.message_handler(commands=["reset"])
def reset_progress(message):
    tg_id = message.from_user.id
    db.reset_user_progress(tg_id)
    bot.send_message(message.chat.id, "✅ Ваш прогресс сброшен. Начинаем заново!")


@bot.message_handler(commands=["admin_reset"])
def admin_reset(message):
    """Админский сброс прогресса любого пользователя по его Telegram ID."""
    # Проверка прав админа
    if message.from_user.id not in ADMIN_TG_IDS:
        bot.send_message(message.chat.id, " Эта команда только для администратора.")
        return
    
    # Парсим ID пользователя из сообщения: /admin_reset 123456789
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(
            message.chat.id,
            "Использование: /admin_reset <telegram_id>\n\n"
            "Пример: /admin_reset 123456789",
        )
        return
    
    target_tg_id = int(parts[1])
    
    # Проверяем, существует ли такой пользователь
    user = db.get_user(target_tg_id)
    if not user:
        bot.send_message(message.chat.id, f"❌ Пользователь с ID {target_tg_id} не найден в базе.")
        return
    
    # Сбрасываем прогресс
    db.reset_user_progress(target_tg_id)
    
    bot.send_message(
        message.chat.id,
        f"✅ Прогресс пользователя {target_tg_id} полностью сброшен.",
    )    


@bot.callback_query_handler(func=lambda call: call.data.startswith("level:"))
def choose_level(call):
    level = call.data.split(":", 1)[1]
    if level not in ("newbie", "known"):
        bot.answer_callback_query(call.id, "Неизвестный уровень")
        return
    db.set_level(call.from_user.id, level)
    bot.answer_callback_query(call.id, "Уровень сохранён")
    edit_or_send(call, MAIN_MENU_TEXT, main_menu_kb())


@bot.callback_query_handler(func=lambda call: call.data == "bonus:claim")
def claim_bonus(call):
    """Начисляем приветственный бонус 10 Prizm."""
    user = db.get_user(call.from_user.id)
    
    if user and user.get("welcome_bonus_claimed"):
        # Бонус уже получен
        bot.answer_callback_query(call.id, "Вы уже получили приветственный бонус!")
        return
    
    # Начисляем бонус
    db.add_pzm(call.from_user.id, 10, "welcome_bonus")
    db.mark_welcome_bonus_claimed(call.from_user.id)
    
    bot.answer_callback_query(call.id, "✅ +10 Prizm!")
    
    # Показываем сообщение про закрепление бота
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=PIN_BOT_TEXT,
        parse_mode="HTML",
        reply_markup=pin_bot_kb(),
    )


@bot.callback_query_handler(func=lambda call: call.data == "pin:instruction")
def show_pin_instruction(call):
    """Показывает инструкцию по закреплению бота."""
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=PIN_INSTRUCTION_TEXT,
        parse_mode="HTML",
        reply_markup=pin_done_kb(),
    )


@bot.callback_query_handler(func=lambda call: call.data == "pin:done")
def pin_done(call):
    """Пользователь закрепил бота — показываем информацию о Daily Bonus."""
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=DAILY_BONUS_INTRO_TEXT,
        parse_mode="HTML",
        reply_markup=daily_bonus_instruction_kb(),
    )


@bot.callback_query_handler(func=lambda call: call.data == "pin:done")
def pin_done(call):
    """Пользователь закрепил бота — показываем информацию о Daily Bonus."""
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=DAILY_BONUS_INTRO_TEXT,
        parse_mode="HTML",
        reply_markup=daily_bonus_instruction_kb(),
    )

        
# @bot.callback_query_handler(func=lambda call: call.data.startswith("menu:"))
# def main_menu(call):
#     section = call.data.split(":", 1)[1]
#     bot.answer_callback_query(call.id)
        
#     if section == "daily_bonus":
#         can_claim, time_left = db.can_claim_daily_bonus(call.from_user.id)
        
#         if can_claim:
#             edit_or_send(call, DAILY_BONUS_MENU_TEXT, daily_bonus_claim_kb())
#         else:
#             text = f"⏰ Вы уже получили Daily Bonus!\n\nСледующий бонус будет доступен через: {time_left}"
#             edit_or_send(call, text, daily_bonus_wait_kb(time_left))
#         return

#     if section == "home":
#         edit_or_send(call, MAIN_MENU_TEXT, main_menu_kb())
#         return

#     if section == "facts":
#         fact = find_next_fact(call.from_user.id)
#         if fact is None:
#             edit_or_send(call, FACTS_ALL_DONE, back_menu_kb())
#         else:
#             edit_or_send(call, format_fact(fact), fact_read_kb(fact["id"]))
#         return

#     if section == "quest":
#         step = find_next_step(call.from_user.id)
#         if step is None:
#             edit_or_send(call, QUEST_ALL_DONE_TEXT, back_menu_kb())
#         else:
#             edit_or_send(call, format_step(step), step_start_kb(step))
#         return

#     if section == "badges":
#         badges = db.get_user_badges(call.from_user.id)
#         if badges:
#             text = "🏅 Ваши бейджи:\n\n" + "\n".join(f"— {b}" for b in badges)
#         else:
#             text = NO_BADGES_TEXT
#         edit_or_send(call, text, back_menu_kb())
#         return

#     if section == "games":
#         markup = types.InlineKeyboardMarkup(row_width=1)
#         markup.add(
#             types.InlineKeyboardButton(" Миф или правда", callback_data="myth:start"),
#             types.InlineKeyboardButton(" Отгадай слово", callback_data="word:start"),
#         )
#         markup.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="menu:home"))
#         edit_or_send(call, "Выберите игру:", markup)
#         return

#     if section == "help":
#         edit_or_send(call, HELP_TEXT, main_menu_kb())
#         return


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact:"))
def fact_flow(call):
    parts = call.data.split(":")
    action = parts[1]

    if action == "next":
        bot.answer_callback_query(call.id)
        fact = find_next_fact(call.from_user.id)
        if fact is None:
            edit_or_send(call, FACTS_ALL_DONE, back_menu_kb())
        else:
            edit_or_send(call, format_fact(fact), fact_read_kb(fact["id"]))
        return

    if action == "quiz":
        bot.answer_callback_query(call.id)
        fact = get_fact_by_id(parts[2])
        if fact is None:
            return
        quiz = fact["quiz"]
        edit_or_send(
            call,
            f"❓ {quiz['question']}",
            quiz_kb(fact["id"], quiz["options"]),
        )
        return

    if action == "ans":
        fact = get_fact_by_id(parts[2])
        if fact is None:
            return
        answer_index = int(parts[3])
        quiz = fact["quiz"]

        if answer_index == quiz["correct_index"]:
            bot.answer_callback_query(call.id)
            extra = ""
            if not db.is_fact_done(call.from_user.id, fact["id"]):
                db.mark_fact_done(call.from_user.id, fact["id"], True)
                db.add_pzm(
                    call.from_user.id,
                    fact["reward_crystals"],
                    f"fact:{fact['id']}",
                )
                if db.count_done_facts(call.from_user.id) == len(FACTS):
                    if db.award_badge_once(call.from_user.id, "facts_master"):
                        title = db.get_badge_title("facts_master")
                        extra = f"\n\n🏅 Новый бейдж: {title}!"
            result_text = (
                f"✅ Верно! +{fact['reward_crystals']} 🔷{extra}\n\n"
                f"{quiz['explanation']}"
            )
            edit_or_send(call, result_text, next_fact_kb())
        else:
            bot.answer_callback_query(call.id, "Неверно, попробуй ещё раз 😉")


@bot.callback_query_handler(func=lambda call: call.data == "academy:old_quest")
def start_old_quest(call):
    """Запуск старого квеста (Демо-квест) из Академии."""
    bot.answer_callback_query(call.id)
    
    # Находим первый шаг квеста
    step = find_next_step(call.from_user.id)
    
    if step is None:
        # Если квест уже пройден — показываем сообщение о завершении
        edit_or_send(call, QUEST_ALL_DONE_TEXT, back_menu_kb("menu:academy"))
    else:
        # Показываем первый шаг
        edit_or_send(call, format_step(step), step_start_kb(step))


@bot.callback_query_handler(func=lambda call: call.data.startswith("quest:step"))
def quest_flow(call):
    parts = call.data.split(":")
    action = parts[1]

    if action == "next":
        bot.answer_callback_query(call.id)
        step = find_next_step(call.from_user.id)
        if step is None:
            edit_or_send(call, QUEST_ALL_DONE_TEXT, back_menu_kb())
        else:
            edit_or_send(call, format_step(step), step_start_kb(step))
        return

    if action == "quiz":
        bot.answer_callback_query(call.id)
        step = get_step_by_id(parts[2])
        if step is None:
            return
        edit_or_send(call, f"❓ {step['question']}", quest_answer_kb(step))
        return

    if action == "ans":
        step = get_step_by_id(parts[2])
        if step is None:
            return
        answer_index = int(parts[3])
        if answer_index == step["correct_index"]:
            bot.answer_callback_query(call.id)
            complete_step(call, step)
        else:
            bot.answer_callback_query(call.id, "Неверно, подумай ещё 😉")
        return

    if action == "done":
        bot.answer_callback_query(call.id)
        step = get_step_by_id(parts[2])
        if step is None:
            return
        complete_step(call, step)


def complete_step(call, step):
    tg_id = call.from_user.id
    if not db.is_step_done(tg_id, step["id"]):
        db.mark_step_done(tg_id, step["id"])
        db.add_pzm(tg_id, step["reward_crystals"], f"quest:{step['id']}")

    extra = ""
    if step.get("badge"):
        if db.award_badge_once(tg_id, step["badge"]):
            title = db.get_badge_title(step["badge"])
            extra = f"\n\n🏅 Новый бейдж: {title}!"

    text = f"✅ Шаг выполнен! +{step['reward_crystals']} 🔷{extra}"

    if find_next_step(tg_id) is None:
        text += "\n\n" + QUEST_FINISHED_TEXT
        edit_or_send(call, text, back_menu_kb())
    else:
        edit_or_send(call, text, quest_next_kb())


@bot.callback_query_handler(func=lambda call: call.data == "bonus:claim_daily")
def claim_daily_bonus_handler(call):
    """Начисляем Daily Bonus."""
    can_claim, next_time = db.can_claim_daily_bonus(call.from_user.id)
    
    if not can_claim:
        bot.answer_callback_query(call.id, f"⏰ Бонус ещё недоступен! Следующий через: {next_time}")
        return
    
    # Начисляем бонус
    streak = db.claim_daily_bonus(call.from_user.id)
    
    bot.answer_callback_query(call.id, f"✅ +1 Prizm! Серия: {streak} дней")
    
    # Показываем сообщение о получении
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=DAILY_BONUS_RECEIVED_TEXT,
        parse_mode="HTML",
        reply_markup=start_quest_kb(),  # ← здесь теперь кнопка "🚀 СТАРТ"
    )   


@bot.callback_query_handler(func=lambda call: call.data == "menu:academy")
def show_academy(call):
    """Показать меню Академии PRIZM."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, ACADEMY_TEXT, academy_kb())


@bot.message_handler(
    func=lambda message: looks_like_seed(message.text),
    content_types=["text"],
)
def seed_guard(message):
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass
    bot.send_message(message.chat.id, SEED_WARNING)


@bot.message_handler(func=lambda message: not message.text.startswith('/'), content_types=["text"])
def unknown_text(message):
    bot.send_message(message.chat.id, UNKNOWN_TEXT, reply_markup=main_menu_kb())


@bot.callback_query_handler(func=lambda call: call.data.startswith("myth:"))
def myth_flow(call):
    parts = call.data.split(":")
    action = parts[1]

    if action == "start":
        bot.answer_callback_query(call.id)
        myth = find_next_myth(call.from_user.id)
        if myth is None:
            edit_or_send(call, MYTHS_ALL_DONE, back_menu_kb())
        else:
            edit_or_send(
                call,
                f"🎭 {myth['statement']}",
                myths_kb(myth["id"], ["✅ Правда", "❌ Миф"]),
            )
        return

    if action == "next":
        bot.answer_callback_query(call.id)
        myth = find_next_myth(call.from_user.id)
        if myth is None:
            edit_or_send(call, MYTHS_ALL_DONE, back_menu_kb())
        else:
            edit_or_send(
                call,
                f"🎭 {myth['statement']}",
                myths_kb(myth["id"], ["✅ Правда", "❌ Миф"]),
            )
        return

    if action == "ans":
        myth = get_myth_by_id(parts[2])
        if myth is None:
            return
        answer_index = int(parts[3])
        # Если myth["answer"] == True (правда), то правильный ответ — индекс 0 ("✅ Правда")
        # Если myth["answer"] == False (миф), то правильный ответ — индекс 1 ("❌ Миф")
        correct_index = 0 if myth["answer"] else 1
        is_correct = answer_index == correct_index

        if not db.is_myth_done(call.from_user.id, myth["id"]):
            db.mark_myth_done(call.from_user.id, myth["id"], is_correct)
            if is_correct:
                db.add_pzm(
                    call.from_user.id,
                    myth["reward_crystals"],
                    f"myth:{myth['id']}",
                )

        if is_correct:
            extra = ""
            if db.count_done_myths(call.from_user.id) == len(MYTHS):
                if db.award_badge_once(call.from_user.id, "myth_master"):
                    extra = "\n\n Новый бейдж: 🎭 Разоблачитель мифов!"
            text = (
                f"✅ Верно! +{myth['reward_crystals']} 🔷{extra}\n\n"
                f"{myth['explanation']}"
            )
            edit_or_send(call, text, next_myth_kb())
        else:
            text = f"❌ Неверно.\n\n{myth['explanation']}"
            edit_or_send(call, text, next_myth_kb())


@bot.callback_query_handler(func=lambda call: call.data.startswith("word:"))
def word_flow(call):
    parts = call.data.split(":")
    action = parts[1]

    if action == "start":
        bot.answer_callback_query(call.id)
        word = find_next_word(call.from_user.id)
        if word is None:
            edit_or_send(call, WORDS_ALL_DONE, back_menu_kb())
        else:
            edit_or_send(
                call,
                f"🧠 Отгадай слово\n\n💡 {word['hint']}",
                words_kb(word["id"], word["options"]),
            )
        return

    if action == "next":
        bot.answer_callback_query(call.id)
        word = find_next_word(call.from_user.id)
        if word is None:
            edit_or_send(call, WORDS_ALL_DONE, back_menu_kb())
        else:
            edit_or_send(
                call,
                f"🧠 Отгадай слово\n\n💡 {word['hint']}",
                words_kb(word["id"], word["options"]),
            )
        return

    if action == "ans":
        word = get_word_by_id(parts[2])
        if word is None:
            return
        answer_index = int(parts[3])
        is_correct = answer_index == word["correct_index"]

        if not db.is_word_done(call.from_user.id, word["id"]):
            db.mark_word_done(call.from_user.id, word["id"], is_correct)
            if is_correct:
                db.add_pzm(
                    call.from_user.id,
                    word["reward_crystals"],
                    f"word:{word['id']}",
                )

        if is_correct:
            extra = ""
            if db.count_done_words(call.from_user.id) == len(WORDS):
                if db.award_badge_once(call.from_user.id, "word_master"):
                    extra = "\n\n Новый бейдж: 🧠 Эрудит Prizm!"
            text = (
                f"✅ Верно! Это «{word['term']}». +{word['reward_crystals']} 🔷{extra}\n\n"
                f"{word['explanation']}"
            )
            edit_or_send(call, text, next_word_kb())
        else:
            edit_or_send(call, "❌ Неверно, попробуй ещё раз 😉", None)


# --- ФИНАЛЬНЫЙ ТЕСТ ---

@bot.callback_query_handler(func=lambda call: call.data == "test:start")
def start_final_test(call):
    if call.id:
        bot.answer_callback_query(call.id)
    test_sessions[call.from_user.id] = {"q_index": 0, "score": 0}
    show_test_question(call)


def show_test_question(call):
    tg_id = call.from_user.id
    session = test_sessions.get(tg_id)
    if not session:
        return
    
    q_index = session["q_index"]
    if q_index >= len(FINAL_TEST_QUESTIONS):
        finish_test(call)
        return
    
    q = FINAL_TEST_QUESTIONS[q_index]
    text = f"🎓 Вопрос {q_index + 1} из {len(FINAL_TEST_QUESTIONS)}\n\n{q['question']}"
    edit_or_send(call, text, final_test_answer_kb(q["id"], q["options"]))


@bot.callback_query_handler(func=lambda call: call.data.startswith("test:ans:"))
def handle_test_answer(call):
    parts = call.data.split(":")
    q_id = parts[2]
    ans_index = int(parts[3])
    tg_id = call.from_user.id
    
    session = test_sessions.get(tg_id)
    if not session:
        return
    
    q = next((q for q in FINAL_TEST_QUESTIONS if q["id"] == q_id), None)
    if not q:
        return
    
    is_correct = (ans_index == q["correct_index"])
    if is_correct:
        session["score"] += 1
    
    result_text = f"{'✅ Верно!' if is_correct else '❌ Неверно.'}\n\n{q['explanation']}"
    edit_or_send(call, result_text, final_test_next_kb())


@bot.callback_query_handler(func=lambda call: call.data == "test:next")
def next_test_question(call):
    bot.answer_callback_query(call.id)
    tg_id = call.from_user.id
    if tg_id in test_sessions:
        test_sessions[tg_id]["q_index"] += 1
    show_test_question(call)


def finish_test(call):
    tg_id = call.from_user.id
    session = test_sessions.pop(tg_id, {"score": 0})
    score = session["score"]
    
    if score >= PASSING_SCORE:
        db.set_final_test_passed(tg_id)
        edit_or_send(call, FINAL_TEST_PASS, final_test_result_kb())
    else:
        fail_text = (
            "❌ К сожалению, вы не набрали проходной балл.\n\n"
            f"Ваш результат: {score} из {len(FINAL_TEST_QUESTIONS)}. "
            f"Нужно минимум {PASSING_SCORE}.\n\n"
            "Не расстраивайтесь! Вы можете пройти тест ещё раз."
        )
        edit_or_send(call, fail_text, final_test_retry_kb())


# --- ЗАЯВКА НА НАГРАДУ ---

@bot.callback_query_handler(func=lambda call: call.data == "reward:claim")
def claim_reward(call):
    bot.answer_callback_query(call.id)
    tg_id = call.from_user.id
    
    # Проверяем, не отправлял ли уже
    if tg_id in awaiting_prizm:
        edit_or_send(call, "Вы уже в процессе отправки адреса.", back_menu_kb())
        return
    
    # Проверяем, есть ли уже заявка
    existing = db.get_user_full_info(tg_id)
    if existing and existing.get("rewards"):
        for reward in existing["rewards"]:
            if reward["status"] == "pending_manual":
                edit_or_send(call, REWARD_ALREADY_CLAIMED, back_menu_kb())
                return
    
    awaiting_prizm.add(tg_id)
    edit_or_send(call, REWARD_CLAIM_TEXT, back_menu_kb())


@bot.message_handler(func=lambda m: m.from_user.id in awaiting_prizm, content_types=["text"])
def handle_prizm_address(message):
    address = message.text.strip().upper()
    
    if not re.match(r"^PRIZM-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{5}$", address):
        bot.send_message(message.chat.id, REWARD_INVALID_ADDRESS)
        return
    
    # Сохраняем адрес в БД
    db.set_prizm_address(message.from_user.id, address)
    
    # Создаём заявку в таблице rewards
    db.create_reward_claim(
        tg_id=message.from_user.id,
        code="prizm_quest_1100",
        reward_type="cashback_1100_pzm",
        wallet_address=address,
        status="pending_manual",
    )
    
    awaiting_prizm.discard(message.from_user.id)
    
    # ВРЕМЕННАЯ ЗАГЛУШКА для GRAM-кошелька
    gram_wallet = "БУДЕТ_УКАЗАН_В_КВЕСТЕ"
    
    # Формируем сообщение для копирования
    copy_text = (
        f"<code>Prizm Quest пройден! 🎉\n\n"
        f"Мой PRIZM-кошелёк:\n{address}\n\n"
        f"Мой GRAM-кошелёк:\n{gram_wallet}\n\n"
        f"Мной куплено 1000 PZM\n"
        f"Выведено на кошелек 1000 PZM\n\n"
        f"#подарок</code>"
    )
    
    bot.send_message(
        message.chat.id,
        f"✅ Ваша заявка сформирована!\n\n"
        f"Скопируйте целиком блок ниже и отправьте в чат:\n\n{copy_text}",
        parse_mode="HTML",
    )
    
    bot.send_message(
        message.chat.id,
        "Организатор проверит, всё ли выполнено верно, и начислит награду. "
        "Обычно это занимает до 24 часов.\n\nСпасибо, что прошли Prizm Quest! 🎉"
    )


# --- АДМИН-КОМАНДЫ ---

@bot.message_handler(commands=["stats"])
def admin_stats(message):
    if not is_admin(message.from_user.id):
        return
    
    stats = db.get_stats()
    
    text = (
        "📊 **Статистика бота:**\n\n"
        f"👥 Всего пользователей: {stats['total_users']}\n"
        f" Активных за 7 дней: {stats['active_7d']}\n"
        f"🟢 Активных за 30 дней: {stats['active_30d']}\n\n"
        f"🎯 Начали квест: {stats['quest_started']}\n"
        f"🎓 Прошли тест: {stats['test_passed']}\n\n"
        f" Запросили награду: {stats['reward_claimed']}\n"
        f" Ожидают выплаты: {stats['reward_pending']}\n"
        f"✅ Получили выплату: {stats['reward_paid']}"
    )
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=["pending"])
def admin_pending(message):
    if not is_admin(message.from_user.id):
        return
    
    claims = db.get_pending_claims()
    
    if not claims:
        bot.send_message(message.chat.id, "⏳ Нет заявок, ожидающих выплаты.")
        return
    
    text = f"⏳ **Ожидают выплаты ({len(claims)}):**\n\n"
    
    for i, claim in enumerate(claims, 1):
        username = f"@{claim['username']}" if claim['username'] else "без username"
        name = claim['first_name'] or ""
        created = claim['created_at']
        wallet = claim['wallet_address']
        
        text += f"{i}. {username} ({name})\n"
        text += f"   Кошелёк: {wallet}\n"
        text += f"   Создана: {created}\n\n"
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=["user"])
def admin_user(message):
    if not is_admin(message.from_user.id):
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /user <tg_id>\nПример: /user 123456789")
        return
    
    try:
        tg_id = int(parts[1])
    except ValueError:
        bot.send_message(message.chat.id, "❌ tg_id должен быть числом.")
        return
    
    info = db.get_user_full_info(tg_id)
    
    if not info:
        bot.send_message(message.chat.id, f"❌ Пользователь с ID {tg_id} не найден.")
        return
    
    username = f"@{info['username']}" if info['username'] else "без username"
    name = info['first_name'] or "без имени"
    
    from datetime import datetime
    
    created = info['created_at']
    days_in_bot = "неизвестно"
    if created:
        try:
            created_dt = datetime.fromisoformat(created)
            days_in_bot = (datetime.now() - created_dt).days
        except:
            pass
    
    last_active = info.get('last_active_at') or "никогда"
    facts = f"{info.get('facts_correct', 0)}/{info.get('facts_total', 0)}"
    quest = info.get('quest_completed', 0)
    myths = f"{info.get('myths_correct', 0)}/{info.get('myths_total', 0)}"
    words = f"{info.get('words_correct', 0)}/{info.get('words_total', 0)}"
    
    badges = info.get('badges', [])
    badges_text = ", ".join(badges) if badges else "нет"
    
    rewards = info.get('rewards', [])
    if rewards:
        rewards_text = "\n".join([
            f"  - {r['code']}: {r['status']} ({r['wallet_address']})"
            for r in rewards
        ])
    else:
        rewards_text = "нет"
    
    inviter = info.get('inviter_username') or "никто"
    referrals = info.get('referrals_count_actual', 0)
    
    text = (
        f"👤 **{username}** ({name})\n"
        f"ID: `{tg_id}`\n\n"
        f"📅 **Активность:**\n"
        f"• Дней в боте: {days_in_bot}\n"
        f"• Последний вход: {last_active}\n"
        f"• Daily Bonus серия: {info.get('daily_bonus_streak', 0)}\n\n"
        f" **Прогресс:**\n"
        f"• Факты: {facts}\n"
        f"• Квест шагов: {quest}\n"
        f"• Мифы: {myths}\n"
        f"• Слова: {words}\n"
        f"• Финальный тест: {'✅' if info.get('final_test_passed') else ''}\n\n"
        f"💎 **Баланс:**\n"
        f"• Кристаллы: {info.get('crystals', 0)}\n\n"
        f"🏆 **Награды:**\n"
        f"• Бейджи: {badges_text}\n"
        f"• Статус: {info.get('level', 'newbie')}\n"
        f"• Заявки:\n{rewards_text}\n\n"
        f"👥 **Рефералы:**\n"
        f"• Пригласил: {inviter}\n"
        f"• Приглашено: {referrals}\n\n"
        f"💳 **Кошельки:**\n"
        f"• PRIZM: {info.get('prizm_address') or 'не указан'}\n"
        f"• TON: {info.get('ton_wallet') or 'не указан'}"
    )
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=["paid"])
def admin_paid(message):
    if not is_admin(message.from_user.id):
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /paid <tg_id>\nПример: /paid 123456789")
        return
    
    try:
        tg_id = int(parts[1])
    except ValueError:
        bot.send_message(message.chat.id, " tg_id должен быть числом.")
        return
    
    info = db.get_user_full_info(tg_id)
    if not info:
        bot.send_message(message.chat.id, f"❌ Пользователь с ID {tg_id} не найден.")
        return
    
    marked = 0
    for reward in info.get('rewards', []):
        if reward['status'] == 'pending_manual':
            db.mark_reward_paid(tg_id, reward['code'])
            marked += 1
    
    if marked > 0:
        bot.send_message(message.chat.id, f"✅ Отмечено {marked} выплат(ы) для пользователя {tg_id}.")
        
        try:
            bot.send_message(
                tg_id,
                " Поздравляем! Ваша заявка на награду подтверждена. "
                "Средства будут отправлены в течение 24 часов."
            )
        except:
            pass
    else:
        bot.send_message(message.chat.id, f"⚠️ У пользователя {tg_id} нет заявок, ожидающих выплаты.")


@bot.message_handler(commands=["broadcast"])
def admin_broadcast(message):
    if not is_admin(message.from_user.id):
        return
    
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.send_message(
            message.chat.id,
            "Использование: /broadcast <фильтр> <текст>\n\n"
            "Фильтры:\n"
            "• all — всем пользователям\n"
            "• active — активные за 30 дней\n"
            "• quest_done — прошли квест\n"
            "• quest_not_done — не прошли квест\n"
            "• inactive — не заходили 7+ дней\n\n"
            "Пример: /broadcast active Привет! Напоминаем о боте."
        )
        return
    
    filter_type = parts[1]
    text = parts[2]
    
    valid_filters = ["all", "active", "quest_done", "quest_not_done", "inactive"]
    if filter_type not in valid_filters:
        bot.send_message(message.chat.id, f"❌ Неверный фильтр. Допустимые: {', '.join(valid_filters)}")
        return
    
    tg_ids = db.get_users_by_filter(filter_type)
    
    if not tg_ids:
        bot.send_message(message.chat.id, "❌ Нет пользователей по этому фильтру.")
        return
    
    sent = 0
    failed = 0
    
    for tg_id in tg_ids:
        try:
            bot.send_message(tg_id, text)
            sent += 1
        except:
            failed += 1
    
    bot.send_message(
        message.chat.id,
        f" Рассылка завершена!\n"
        f"• Отправлено: {sent}\n"
        f"• Ошибок: {failed}\n"
        f"• Всего: {len(tg_ids)}"
    )


@bot.message_handler(commands=["export"])
def admin_export(message):
    if not is_admin(message.from_user.id):
        return
    
    csv_data = db.export_to_csv()
    
    if not csv_data:
        bot.send_message(message.chat.id, " Нет данных для экспорта.")
        return
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write(csv_data)
        temp_path = f.name
    
    try:
        with open(temp_path, 'rb') as f:
            bot.send_document(message.chat.id, f, caption="📊 Экспорт данных бота")
    finally:
        os.unlink(temp_path)

def _open_media(ref):
    """Если ref — существующий файл, вернуть открытый файл; иначе None (это file_id)."""
    if isinstance(ref, str) and os.path.isfile(ref):
        return open(ref, "rb")
    return None

    
# === КОНЕЦ: АДМИН-КОМАНД ===


def generate_captcha_question():
    """Генерирует простой математический пример и варианты ответов."""
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    correct = a + b
    
    wrong_options = set()
    while len(wrong_options) < 2:
        wrong = correct + random.choice([-2, -1, 1, 2])
        if wrong > 0 and wrong != correct:
            wrong_options.add(wrong)
    
    options = [correct] + list(wrong_options)
    random.shuffle(options)
    
    return {
        "text": f"Сколько будет {a} + {b}?",
        "correct": correct,
        "options": options,
    }


def send_captcha(chat_id):
    """Показывает пользователю новую капчу."""
    q = generate_captcha_question()
    bot.send_message(
        chat_id,
        f"{CAPTCHA_TEXT}\n\n<b>{q['text']}</b>",
        parse_mode="HTML",
        reply_markup=captcha_kb(q["correct"], q["options"]),
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("captcha:"))
def handle_captcha(call):
    """Обрабатывает ответ на капчу."""
    parts = call.data.split(":")
    result = parts[1]
    correct_answer = int(parts[2])
    
    if result == "ok":
        db.set_captcha_passed(call.from_user.id)
        bot.answer_callback_query(call.id, "✅ Верно!")
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=welcome_kb(),
        )
    else:
        bot.answer_callback_query(call.id, "Неверно, попробуй ещё раз")
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=CAPTCHA_FAIL_TEXT.format(correct=correct_answer),
            parse_mode="HTML",
        )
        import time
        time.sleep(1.5)
        send_captcha(call.message.chat.id)

# ==============================================================================
# ОБРАБОТЧИКИ НОВОГО ГЛАВНОГО МЕНЮ
# ==============================================================================

@bot.callback_query_handler(func=lambda call: call.data == "menu:home")
def show_main_menu(call):
    """Главное меню (по кнопке)."""
    bot.answer_callback_query(call.id)
    text, markup = build_main_menu(call.from_user.id, call.from_user.first_name)
    edit_or_send(call, text, markup)


def build_main_menu(tg_id, first_name):
    """Единый текст + клавиатура главного меню (для кнопки и для /menu)."""
    user = db.get_user(tg_id)
    balance = user.get("pzm", 0) if user else 0
    referral_link = f"https://t.me/PrizmQuestBot?start=ref{tg_id}"
    text = (
        f"Здравствуйте, {first_name}! 👋\n\n"
        f"💎 <b>Ваш баланс:</b> {balance} PZM\n"
        f"🔗 <b>Ваша реферальная ссылка:</b>\n"
        f"<code>{referral_link}</code>\n\n"
        f"🎯 Увеличьте свой баланс прямо сейчас! Пройдите интерактивное обучение "
        f"с наградами по кнопке <b>🚀 СТАРТ</b> 👇"
    )
    return text, main_menu_kb()


@bot.callback_query_handler(func=lambda call: call.data == "menu:daily_bonus")
def show_daily_bonus(call):
    """Раздел Daily Bonus в главном меню."""
    bot.answer_callback_query(call.id)
    can_claim, time_left = db.can_claim_daily_bonus(call.from_user.id)

    if can_claim:
        edit_or_send(call, DAILY_BONUS_MENU_TEXT, daily_bonus_claim_kb())
    else:
        text = (
            f"⏰ Вы уже получили Daily Bonus сегодня!\n\n"
            f"Следующий бонус будет доступен через: <b>{time_left}</b>"
        )
        edit_or_send(call, text, daily_bonus_wait_kb(time_left))


@bot.callback_query_handler(func=lambda call: call.data == "menu:academy")
def show_academy(call):
    """Академия PRIZM."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, ACADEMY_TEXT, academy_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:start")
def show_start(call):
    """Кнопка СТАРТ — начало обучения."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, START_TEXT, start_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:profile")
def show_profile(call):
    """Профиль."""
    bot.answer_callback_query(call.id)
    user = db.get_user(call.from_user.id)
    balance = user.get("pzm", 0) if user else 0
    achievements = user.get("achievements", 0) if user else 0
    referrals = user.get("referrals_count", 0) if user else 0
    
    text = PROFILE_TEXT.format(
        balance=balance,
        achievements=achievements,
        referrals=referrals
    )
    edit_or_send(call, text, profile_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:wallet")
def show_wallet(call):
    """Кошелек."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, WALLET_TEXT, wallet_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:buy")
def show_buy(call):
    """Купить PZM."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, BUY_TEXT, buy_pzm_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:airdrop")
def show_airdrop(call):
    """PRIZM Airdrop."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, AIRDROP_TEXT, airdrop_kb())


@bot.callback_query_handler(func=lambda call: call.data == "menu:settings")
def show_settings(call):
    """Настройки."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, SETTINGS_TEXT, settings_kb())


@bot.callback_query_handler(func=lambda call: call.data == "academy:security")
def show_security(call):
    """Раздел Безопасность."""
    bot.answer_callback_query(call.id)
    text = (
        "🛡 <b>Безопасность в PRIZM</b>\n\n"
        "🔑 <b>Парольная фраза — главный ключ.</b> Храните на бумаге в надёжном месте, "
        "никому не передавайте.\n\n"
        "🚫 Никогда не вводите фразу на сторонних сайтах, не пересылайте в чатах и не храните в скриншотах, "
        "(в том числе не отправляйте её в этот бот).\n\n"
        "💬 Поддержка PRIZM <b>никогда</b> не попросит вашу парольную фразу. Она не хранится "
        "ни на одном сервере в мире, поэтому восстановить её при потере невозможно.\n\n"
        "✅ Перед отправкой перевода внимательно проверяйте адрес получателя и комментарий.\n\n"
        "🛜 Никогда не вводите пароли через общественный Wi-Fi. В открытых сетях "
        "(в кафе, аэропортах, отелях) злоумышленники могут перехватывать трафик и "
        "за считанные минуты украсть средства.\n\n"
        "<b>Соблюдая эти базовые правила, вы сохраните свои монеты в безопасности</b> 💜\n\n"
        "🔐 Хотите сделать свой пароль по-настоящему неуязвимым? Мы подготовили подробную инструкцию о том, "
        "как составить надёжную фразу и правильно её хранить, чтобы не потерять.\n\n"
        "Загляните в памятку 👇"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("🔐 Памятка: пароли и хранение", callback_data="stub:password_memo"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:academy"))
    edit_or_send(call, text, markup)

    #edit_or_send(call, text, back_menu_kb("menu:academy"))


@bot.callback_query_handler(func=lambda call: call.data == "academy:password_memo")
def show_password_memo(call):
    """Памятка: надёжные пароли и правила хранения."""
    bot.answer_callback_query(call.id)
    text = (
        "🔐 <b>Памятка: надёжные пароли и хранение</b>\n\n"
        "<b>Как придумать надёжный пароль:</b>\n"
        "• Длина от 12–16 символов.\n"
        "• Буквы + цифры + символы, без словарных слов и дат рождения.\n"
        "• Уникальный пароль для каждого сервиса — не повторяйте.\n"
        "• Для обычных паролей удобен менеджер паролей.\n\n"
        "<b>Как хранить:</b>\n"
        "• 🔑 Парольную фразу кошелька — только на бумаге (или металле), офлайн.\n"
        "• ❌ Не в телефоне, не в облаке, не в почте, не в скриншотах и не в менеджере паролей.\n"
        "• 🗂 Сделайте 2–3 копии и храните в разных надёжных местах.\n"
        "• 🔥 Защитите от огня и воды (металлическая пластина или ламинат).\n"
        "• 🤫 Никому не сообщайте и не показывайте.\n\n"
        "💡 <b>Важно:</b> обычные пароли — в менеджере. Парольная фраза кошелька — "
        "только бумага. Это разные правила!\n\n"
        "Сохранили фразу правильно — ваши монеты под защитой 💜"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("⬅️ Назад к безопасности", callback_data="academy:security"))
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data == "menu:games")
def show_games(call):
    """Игры."""
    bot.answer_callback_query(call.id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🔤 Отгадай слово", callback_data="games:stub"),
    )
    markup.add(
        types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:home")
    )
    edit_or_send(call, "<b>🎮 Игры</b>\n\nВыберите игру:", markup)


@bot.callback_query_handler(func=lambda call: call.data == "menu:help")
def show_help(call):
    """Помощь."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, HELP_TEXT_NEW, help_kb())


@bot.callback_query_handler(func=lambda call: call.data == "academy:instructions")
def show_instructions(call):
    """Инструкции."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, INSTRUCTIONS_TEXT, instructions_kb())


@bot.callback_query_handler(func=lambda call: call.data == "profile:referrals")
def show_referrals(call):
    """Рефералы."""
    bot.answer_callback_query(call.id)
    user = db.get_user(call.from_user.id)
    referral_link = f"https://t.me/PrizmQuestBot?start=ref{call.from_user.id}"
    referrals_count = user.get("referrals_count", 0) if user else 0
    
    text = REFERRALS_TEXT.format(
        referral_link=referral_link,
        referrals_count=referrals_count
    )
    edit_or_send(call, text, referrals_kb())


@bot.callback_query_handler(func=lambda call: call.data == "profile:achievements")
def show_achievements(call):
    """Достижения."""
    bot.answer_callback_query(call.id)
    
    # Функция уже возвращает готовые названия бейджей
    badges = db.get_user_badges(call.from_user.id)
    
    if badges:
        badge_list = "\n".join(f"• {name}" for name in badges)
        text = (
            f"<b>🏆 Ваши достижения</b>\n\n"
            f"Получено бейджей: <b>{len(badges)}</b>\n\n"
            f"{badge_list}\n\n"
            f"Продолжайте обучение, чтобы открыть новые достижения! 💎"
        )
    else:
        text = (
            f"<b>🏆 Ваши достижения</b>\n\n"
            f"У вас пока нет бейджей.\n\n"
            f"Пройдите обучение, чтобы получить первый бейдж! 💎"
        )
    
    edit_or_send(call, text, achievements_kb())


@bot.callback_query_handler(func=lambda call: call.data == "academy:final_test")
def show_final_test(call):
    """Показать финальный тест (перенаправление на старую логику)."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, "🎓 Готовы пройти финальный тест?", final_test_start_kb())


@bot.callback_query_handler(func=lambda call: call.data == "buy:instructions")
def show_buy_instructions(call):
    """Инструкции по покупке."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, BUY_INSTRUCTIONS_TEXT, instructions_kb())


@bot.callback_query_handler(func=lambda call: call.data == "academy:crypto_alphabet")
def show_crypto_alphabet(call):
    """Старые факты (Крипто-азбука) — 10 уроков про блокчейн."""
    bot.answer_callback_query(call.id)
    fact = find_next_fact(call.from_user.id)
    if fact is None:
        edit_or_send(call, FACTS_ALL_DONE, back_menu_kb("menu:academy"))
    else:
        edit_or_send(call, format_fact(fact), fact_read_kb(fact["id"]))


@bot.callback_query_handler(func=lambda call: call.data == "academy:old_quest")
def show_old_quest(call):
    """Старый квест (Демо-квест)."""
    bot.answer_callback_query(call.id)
    step = find_next_step(call.from_user.id)
    if step is None:
        edit_or_send(call, QUEST_ALL_DONE_TEXT, back_menu_kb("menu:academy"))
    else:
        edit_or_send(call, format_step(step), step_start_kb(step))


@bot.callback_query_handler(func=lambda call: call.data == "ach:badges")
def show_badges(call):
    """Мои бейджи."""
    bot.answer_callback_query(call.id)
    badges = db.get_user_badges(call.from_user.id)
    if badges:
        text = "🏅 Ваши бейджи:\n\n" + "\n".join(f"— {b}" for b in badges)
    else:
        text = NO_BADGES_TEXT
    edit_or_send(call, text, back_menu_kb("menu:profile"))


@bot.callback_query_handler(func=lambda call: call.data == "academy:final_test")
def show_final_test(call):
    """Финальный тест."""
    bot.answer_callback_query(call.id)
    edit_or_send(call, "🎓 Готовы пройти финальный тест?", final_test_start_kb())


# ==============================================================================
# ОБРАБОТЧИКИ 10 ФАКТОВ О PRIZM
# ==============================================================================

@bot.callback_query_handler(func=lambda call: call.data == "academy:facts_progress")
def facts_progress_back(call):
    """Вернуться к экрану прогресса."""
    bot.answer_callback_query(call.id)
    show_facts_progress(call)


def show_facts_progress(call):
    """Экран прогресса 10 фактов со списком."""
    completed = db.get_facts10_completed(call.from_user.id)
    total = len(facts_10.FACTS)
    crystals = db.get_knowledge_crystals(call.from_user.id)
    balance = db.get_pzm_balance(call.from_user.id)
    
    # Прогресс-бары
    facts_filled = "💎" * len(completed)
    facts_empty = "🤍" * (total - len(completed))
    
    # Считаем пройденные этапы квеста
    quest_progress = 0
    for step_id in range(1, 6):
        if db.is_quest_step_completed(call.from_user.id, step_id):
            quest_progress += 1
    
    quest_filled = "💜" * quest_progress
    quest_empty = "🤍" * (5 - quest_progress)
    
    # Бейджи
    badges = db.get_user_badges(call.from_user.id)
    badges_text = ", ".join(db.BADGE_TITLES.get(b, b) for b in badges) if badges else "пока нет"
    
    # Найти следующий непройденный факт
    next_fact_id = None
    for fact in facts_10.FACTS:
        if fact["id"] not in completed:
            next_fact_id = fact["id"]
            break
    
    # Формируем текст
    text = (
        f"<b>🎓 Ваше обучение Prizm</b>\n\n"
        f"Факты: <b>{len(completed)}/{total}</b>\n"
        f"{facts_filled}{facts_empty}\n\n"
        f"Квест: <b>{quest_progress}/5</b>\n"
        f"{quest_filled}{quest_empty}\n\n"
        f"💎 Кристаллы Знания: <b>{crystals}</b>\n"
        f"💸 Баланс PZM: <b>{balance}</b>\n\n"
        f"🏆 Бейджи: {badges_text}\n\n"
        f"Нажмите на факт, чтобы прочитать или продолжить 👇"
    )
    
    # Создаём клавиатуру со списком фактов
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    for fact in facts_10.FACTS:
        fid = fact["id"]
        short_title = fact.get("short_title", f"Факт №{fid}")
        
        if fid in completed:
            # Пройденный факт — можно перечитать
            button_text = f"✅ {fid}. {short_title}"
            callback = f"fact10:review:{fid}"
        elif fid == next_fact_id:
            # Следующий факт — продолжить обучение
            button_text = f"▶️ {fid}. {short_title}"
            callback = f"fact10:start:{fid}"
        else:
            # Будущие факты — не показываем
            continue
        
        markup.add(types.InlineKeyboardButton(button_text, callback_data=callback))

    # Кнопка перехода к квесту (если пройдено >= 3 фактов)
    if len(completed) >= 3:
        markup.add(
            types.InlineKeyboardButton("💳 Кошелёк Prizm", callback_data="quest:intro_start")
        )
        
        # Кнопка Этапа 1 Квеста
        quest_step_1_completed = db.is_quest_step_completed(call.from_user.id, 1)
        if quest_step_1_completed:
            markup.add(
                types.InlineKeyboardButton("✅ Этап 1: Создание кошелька", callback_data="new_quest:step_show:1")
            )
        else:
            markup.add(
                types.InlineKeyboardButton("🚀 Создать кошелёк", callback_data="new_quest:step_show:1")
            )

    # Кнопка для получения артефакта, если все факты пройдены
    if len(completed) == 10:  # Артефакт только после всех 10 фактов
        markup.add(
            types.InlineKeyboardButton(
                "🌈 Забрать артефакт «Спектр Знания»",
                callback_data="fact10:all_done"
            )
        )

        # Кнопка сброса для админа
    if call.from_user.id in ADMIN_TG_IDS and completed:
        markup.add(
            types.InlineKeyboardButton("🔄 Начать сначала", callback_data="fact10:reset")
        )

    markup.add(
        types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:academy")
    )
    
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data == "academy:facts_start")
def start_facts_10(call):
    """Показать экран прогресса 10 фактов."""
    bot.answer_callback_query(call.id)
    show_facts_progress(call)


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:start:"))
def show_fact_by_id(call):
    """Показать конкретный факт по id (для кнопки 'Следующий факт')."""
    bot.answer_callback_query(call.id)
    fact_id = int(call.data.split(":")[2])
    fact = facts_10.get_fact_by_id(fact_id)
    
    if fact is None:
        edit_or_send(call, "Факт не найден.", back_menu_kb("menu:academy"))
        return
    
    text = facts_10.get_fact_step_text(fact, 0)
    edit_or_send(call, text, fact_step_kb(fact_id, 0, len(fact["steps"])))


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:step:"))
def show_fact_step(call):
    """Показать конкретный шаг факта."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    fact_id = int(parts[2])
    step_index = int(parts[3])
    
    fact = facts_10.get_fact_by_id(fact_id)
    if fact is None:
        return
    
    text = facts_10.get_fact_step_text(fact, step_index)
    if text is None:
        return
    
    edit_or_send(call, text, fact_step_kb(fact_id, step_index, len(fact["steps"])))


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:quiz:"))
def show_fact_quiz(call):
    """Показать вопрос по факту и начислить Кристалл Знания за прочтение."""
    bot.answer_callback_query(call.id)
    fact_id = int(call.data.split(":")[2])
    fact = facts_10.get_fact_by_id(fact_id)
    
    if fact is None:
        return
    
    # Если факт ещё не отмечен как прочитанный — отмечаем и начисляем Кристалл
    if not db.is_fact10_completed(call.from_user.id, fact_id):
        db.mark_fact10_completed(call.from_user.id, fact_id)
        db.add_knowledge_crystal(call.from_user.id)
    
    # Формируем текст: прогресс + вопрос
    progress_text = fact.get("progress", "")
    question_text = f"❓ <b>{fact['quiz']['question']}</b>\n\n"
    options_text = "\n".join(fact["quiz"]["options"])
    
    full_text = f"{progress_text}\n\n{question_text}{options_text}"
    edit_or_send(call, full_text, fact_quiz_kb(fact_id, len(fact["quiz"]["options"])))


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:ans:"))
def answer_fact_quiz(call):
    """Обработать ответ на вопрос факта."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    fact_id = int(parts[2])
    answer_index = int(parts[3])
    
    fact = facts_10.get_fact_by_id(fact_id)
    if fact is None:
        return
    
    quiz = fact["quiz"]
    is_correct = answer_index == quiz["correct_index"]
    
    badge_text = ""
    if is_correct:
        # Проверяем, начислены ли уже PZM за этот факт (через ledger)
        pzm_rewarded = db.is_fact10_pzm_rewarded(call.from_user.id, fact_id)
        
        if not pzm_rewarded:
            # PZM ещё не начислены — начисляем
            db.add_pzm(call.from_user.id, fact["reward_pzm"], f"fact10_{fact_id}")
            
            # Проверяем и выдаём бейдж
            badge_id = fact.get("badge_after")
            if badge_id and badge_id in db.BADGE_TITLES:
                if db.award_badge_once(call.from_user.id, badge_id):
                    badge_text = f"\n\n🏆 <b>Новый бейдж: «{db.BADGE_TITLES[badge_id]}»!</b>"
    
    # Формируем текст результата
    if is_correct:
        explanation = quiz["correct_explanation"]
        result_text = (
            f"✅ <b>Верно!</b> +{fact['reward_pzm']} PZM\n\n"
            f"{explanation}{badge_text}"
        )
    else:
        explanation = quiz["wrong_explanations"][answer_index]
        result_text = f"❌ <b>Неверно.</b>\n\n{explanation}"
    
    # Определяем следующий факт
    completed = db.get_facts10_completed(call.from_user.id)
    next_fact = None
    for f in facts_10.FACTS:
        if f["id"] not in completed:
            next_fact = f
            break
    
    next_fact_id = next_fact["id"] if next_fact else None
    
    # Клавиатура (кнопка "Узнать о кошельке" уже добавлена внутри fact_result_kb)
    keyboard = fact_result_kb(fact_id, is_correct, next_fact_id)
    edit_or_send(call, result_text, keyboard)


@bot.callback_query_handler(func=lambda call: call.data == "fact10:all_done")
def facts_all_done(call):
    """Все факты пройдены."""
    bot.answer_callback_query(call.id)
    text = (
        "🎉 <b>Поздравляем! Вы прошли все 10 фактов о Prizm!</b>\n\n"
        "Вы собрали все 💎 Кристаллы Знания и готовы к следующему этапу — Квесту из 5 шагов.\n\n"
        "В Квесте вы:\n"
        "• Создадите личный PRIZM-кошелёк\n"
        "• Получите подарок 1100 PZM\n"
        "• Откроете доступ к мини-играм\n\n"
        "Готовы начать? Жмите кнопку ниже 👇"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🟣 Начать Квест", callback_data="academy:quest"),
        types.InlineKeyboardButton("🏠 Главное меню", callback_data="menu:home")
    )
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data == "profile:balance")
def show_balance(call):
    """Показать баланс PZM и Кристаллов Знания."""
    bot.answer_callback_query(call.id)
    pzm = db.get_pzm_balance(call.from_user.id)
    crystals = db.get_knowledge_crystals(call.from_user.id)
    
    text = (
        f"<b>💎 Ваш баланс:</b>\n\n"
        f"💸 <b>PZM:</b> {pzm} монет\n"
        f"💎 <b>Кристаллы Знания:</b> {crystals}/10\n\n"
        f"Пройдите обучение, чтобы собрать все 10 Кристаллов и получить артефакт «Спектр Знания»!"
    )
    
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:profile")
    )
    
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:review:"))
def review_fact(call):
    """Открыть пройденный факт. Если PZM не получены — показать вопрос с начислением."""
    bot.answer_callback_query(call.id)
    fact_id = int(call.data.split(":")[2])
    fact = facts_10.get_fact_by_id(fact_id)
    
    if fact is None:
        return
    
    # Проверяем, получены ли PZM за этот факт
    pzm_rewarded = db.is_fact10_pzm_rewarded(call.from_user.id, fact_id)
    
    if not pzm_rewarded:
        # PZM не получены — показываем обычный вопрос с начислением
        progress_text = fact.get("progress", "")
        question_text = f"❓ <b>{fact['quiz']['question']}</b>\n\n"
        options_text = "\n".join(fact["quiz"]["options"])
        full_text = f"{progress_text}\n\n{question_text}{options_text}"
        edit_or_send(call, full_text, fact_quiz_kb(fact_id, len(fact["quiz"]["options"])))
    else:
        # PZM уже получены — режим чтения
        text = facts_10.get_fact_step_text(fact, 0)
        edit_or_send(call, text, fact_review_step_kb(fact_id, 0, len(fact["steps"])))


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:review_step:"))
def review_fact_step(call):
    """Показать следующий шаг в режиме чтения."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    fact_id = int(parts[2])
    step_index = int(parts[3])
    
    fact = facts_10.get_fact_by_id(fact_id)
    if fact is None:
        return
    
    text = facts_10.get_fact_step_text(fact, step_index)
    if text is None:
        return
    
    edit_or_send(call, text, fact_review_step_kb(fact_id, step_index, len(fact["steps"])))


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:review_quiz:"))
def review_fact_quiz(call):
    """Показать вопрос в режиме чтения (без наград)."""
    bot.answer_callback_query(call.id)
    fact_id = int(call.data.split(":")[2])
    fact = facts_10.get_fact_by_id(fact_id)
    
    if fact is None:
        return
    
    question_text = f"❓ <b>{fact['quiz']['question']}</b>\n\n"
    options_text = "\n".join(fact["quiz"]["options"])
    full_text = f"{question_text}{options_text}"
    
    # Используем обычную клавиатуру с вариантами, но с пометкой "режим чтения"
    markup = types.InlineKeyboardMarkup(row_width=4)
    buttons = []
    for i in range(len(fact["quiz"]["options"])):
        buttons.append(
            types.InlineKeyboardButton(
                str(i + 1),
                callback_data=f"fact10:review_ans:{fact_id}:{i}"
            )
        )
    markup.add(*buttons)
    markup.add(
        types.InlineKeyboardButton("⬅️ К списку фактов", callback_data="academy:facts_start")
    )
    
    edit_or_send(call, full_text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("fact10:review_ans:"))
def review_fact_answer(call):
    """Обработать ответ в режиме чтения (без наград)."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    fact_id = int(parts[2])
    answer_index = int(parts[3])
    
    fact = facts_10.get_fact_by_id(fact_id)
    if fact is None:
        return
    
    quiz = fact["quiz"]
    is_correct = answer_index == quiz["correct_index"]
    
    if is_correct:
        explanation = quiz["correct_explanation"]
        # Убираем фразу "Переходим к следующему факту" — в режиме чтения она не нужна
        explanation = explanation.replace("Переходим к следующему факту 👇", "").strip()
        
        result_text = (
            f"✅ <b>Верно!</b>\n\n"
            f"{explanation}\n\n"
            f"<i>Вы уже получали награду за этот факт. Но отлично, что освежили знания!</i>"
        )
    else:
        explanation = quiz["wrong_explanations"][answer_index]
        result_text = f"❌ <b>Неверно.</b>\n\n{explanation}"
    
    edit_or_send(call, result_text, fact_review_result_kb(fact_id, is_correct))


@bot.callback_query_handler(func=lambda call: call.data == "fact10:reset")
def reset_facts_progress(call):
    """Сбросить прогресс фактов (только для админа)."""
    bot.answer_callback_query(call.id)
    
    # Проверка прав админа
    if call.from_user.id not in ADMIN_TG_IDS:
        bot.answer_callback_query(call.id, "Эта функция только для администратора.", show_alert=True)
        return
    
    # Сбрасываем прогресс фактов + кристаллы + записи в ledger
    conn = db.get_connection()
    try:
        conn.execute("DELETE FROM fact10_progress WHERE tg_id = ?", (call.from_user.id,))
        conn.execute("DELETE FROM pzm_ledger WHERE tg_id = ? AND reason LIKE 'fact10_%'", (call.from_user.id,))
        conn.execute(
            "UPDATE users SET knowledge_crystals = 0, updated_at = datetime('now') WHERE tg_id = ?",
            (call.from_user.id,)
        )
        conn.commit()
    finally:
        conn.close()
    
    bot.answer_callback_query(call.id, "✅ Прогресс фактов и кристаллы сброшены!", show_alert=True)
    show_facts_progress(call)


@bot.callback_query_handler(func=lambda call: call.data == "quest:intro_start")
def quest_intro_start(call):
    """Показать первый экран введения в квест (после 3-го факта)."""
    print(f"✅ quest_intro_start вызван! call.data = {call.data}")
    bot.answer_callback_query(call.id)
    
    text = quest_intro.SCREENS["intro_start"]["text"]
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("Далее ➡️", callback_data="quest:intro_screen:wallet_video")
    )
    markup.add(
        types.InlineKeyboardButton("⬅️ Назад к фактам", callback_data="academy:facts_start")
    )
    
    print(f"📤 Отправляем текст: {text[:50]}...")
    edit_or_send(call, text, markup)
    print(f"✅ Готово!")


@bot.callback_query_handler(func=lambda call: call.data.startswith("quest:intro_screen:"))
def quest_intro_screen(call):
    """Показать экран введения в квест."""
    bot.answer_callback_query(call.id)
    screen_id = call.data.split(":")[2]
    screen = quest_intro.get_screen(screen_id)
    
    if screen is None:
        return
    
    # Создаем клавиатуру
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    # Кнопка "Далее" или "Создать кошелёк"
    if screen["next_screen"]:
        markup.add(
            types.InlineKeyboardButton(
                screen["next_button"],
                callback_data=f"quest:intro_screen:{screen['next_screen']}"
            )
        )
    else:
        # Конец intro — переход к Этапу 1 Квеста
        markup.add(
            types.InlineKeyboardButton(screen["next_button"], callback_data="new_quest:step_show:1")
        )
    
    # Кнопка "Назад" (если есть предыдущий экран)
    prev_screen = screen.get("prev_screen")
    if prev_screen:
        markup.add(
            types.InlineKeyboardButton(
                "⬅️ Назад",
                callback_data=f"quest:intro_screen:{prev_screen}"
            )
        )
    else:
        # Первый экран — кнопка ведёт к списку фактов
        markup.add(
            types.InlineKeyboardButton("⬅️ К списку фактов", callback_data="academy:facts_start")
        )
    
    # Отправка контента
    if screen["type"] == "video":
        try:
            file_id = screen.get("file_id")
            if file_id:
                bot.send_video(
                    chat_id=call.message.chat.id,
                    video=file_id,
                    caption=screen["text"],
                    parse_mode="HTML",
                    reply_markup=markup
                )
            else:
                import os
                video_path = screen["video_path"]
                if not os.path.exists(video_path):
                    raise FileNotFoundError("Видео не найдено")
                with open(video_path, "rb") as video:
                    bot.send_video(
                        chat_id=call.message.chat.id,
                        video=video,
                        caption=screen["text"],
                        parse_mode="HTML",
                        reply_markup=markup
                    )
        except Exception as e:
            try:
                bot.send_message(
                    chat_id=call.message.chat.id,
                    text=screen["text"],
                    parse_mode="HTML",
                    reply_markup=markup
                )
            except Exception:
                bot.send_message(call.message.chat.id, screen["text"])
            
            warning_text = (
                "📡 <i>Не удалось загрузить видео из-за сбоя связи. "
                "Текст выше содержит всю важную информацию!</i>\n\n"
                "Что делаем дальше? 👇"
            )
            
            retry_markup = types.InlineKeyboardMarkup(row_width=1)
            retry_markup.add(
                types.InlineKeyboardButton(
                    "🔄 Попробовать загрузить видео ещё раз",
                    callback_data=f"quest:intro_screen:{screen_id}"
                )
            )
            retry_markup.add(
                types.InlineKeyboardButton(
                    "➡️ Далее (без видео)",
                    callback_data=f"quest:intro_screen:{screen['next_screen']}" if screen['next_screen'] else "new_quest:step_show:1"
                )
            )
            
            bot.send_message(call.message.chat.id, warning_text, reply_markup=retry_markup)
            print(f"⚠️ Ошибка загрузки видео: {e}")
    else:
        edit_or_send(call, screen["text"], markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_show:"))
def quest_step_show(call):
    """Показать этап квеста (экран выбора способа)."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)

    if step is None:
        edit_or_send(call, "Этап не найден.", back_menu_kb("academy:quest"))
        return

    warning_read = db.is_quest_warning_read(call.from_user.id)
    is_completed = db.is_quest_step_completed(call.from_user.id, step_id)

    # Если этап пройден — добавляем пометку в текст (СОХРАНЕНО)
    text = step["text"]
    if is_completed:
        text += "\n\n<i>✅ Этот этап уже пройден. Вы можете вернуться сюда, чтобы освежить инструкцию.</i>"

    # Этап 4: подставляем PRIZM-адрес участника из БД
    if step_id == 4:
        p = db.get_quest_participant(call.from_user.id)
        addr = p[0] if p and p[0] else "ваш PRIZM-адрес (появится после Этапа 2)"
        text = text.replace("{my_prizm}", addr)

    # Клавиатура: этап 3 — кнопка «Купить», остальные — выбор способа
    if step_id == 3:
        markup = quest_step3_intro_kb(step_id)
    elif step_id == 4:
        markup = quest_step4_intro_kb(step_id)   
    elif step_id == 5:
        markup = quest_step5_intro_kb(step_id)
    else:
        markup = quest_step_choice_kb(
            step_id,
            step["guide_buttons"],
            step.get("extra_buttons")
        )

    # НОВОЕ: если у этапа есть скриншот — отправляем фото с текстом
    chat_id = call.message.chat.id
    screens = step.get("screenshots") or []
    if len(screens) == 1:
        f = _open_media(screens[0])
        try:
            bot.send_photo(
                chat_id,
                photo=f if f else screens[0],
                caption=text,
                parse_mode="HTML",
                reply_markup=markup
            )
            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass
            return
        except Exception as e:
            print(f"⚠️ Ошибка фото step_show: {e}")
        finally:
            if f:
                f.close()

    # Если фото нет (или не отправилось) — обычный текст
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_warning:"))
def quest_step_warning(call):
    """Показать примечание внутри этапа и отметить прочитанным."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)

    if step is None or "warning" not in step:
        bot.answer_callback_query(call.id, "Предупреждение не найдено", show_alert=True)
        return

    # Отмечаем как прочитанное
    db.mark_quest_warning_read(call.from_user.id)

    edit_or_send(call, step["warning"], quest_step_warning_kb(step_id))


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_guide:"))
def quest_step_guide(call):
    """Показать инструкцию: скриншот(ы) + текст с кнопками."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    step_id = int(parts[2])
    guide_id = parts[3]

    step = quest_steps.get_step(step_id)
    if step is None:
        return
    guide = step.get("guides", {}).get(guide_id)
    if guide is None:
        bot.answer_callback_query(call.id, "Инструкция не найдена", show_alert=True)
        return

    chat_id = call.message.chat.id

    # Собираем текст инструкции
    text = f"<b>{guide['title']}</b>\n\n{guide['text']}"

    # Для Этапа 2 используем специальную клавиатуру
    if step_id == 2:
        markup = quest_step_2_guide_kb(step_id, guide)
    elif step_id == 3:
        markup = quest_step_3_guide_kb(step_id, guide)
    elif step_id == 4:
        markup = quest_step4_guide_kb(step_id, guide)
    else:
        markup = quest_step_guide_kb(step_id, guide)

    screens = guide.get("screenshots") or []

    if len(screens) == 1:
        f = _open_media(screens[0])
        try:
            bot.send_photo(
                chat_id=chat_id,
                photo=f if f else screens[0],
                caption=text,
                parse_mode="HTML",
                reply_markup=markup
            )
        except Exception as e:
            print(f"⚠️ Ошибка фото ({screens[0][:40]}): {e}")
            bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=markup)
        finally:
            if f:
                f.close()
    elif len(screens) > 1:
        media, opened = [], []
        try:
            for ref in screens:
                f = _open_media(ref)
                if f:
                    opened.append(f)
                    media.append(types.InputMediaPhoto(media=f))
                else:
                    media.append(types.InputMediaPhoto(media=ref))
            bot.send_media_group(chat_id=chat_id, media=media)
        except Exception as e:
            print(f"⚠️ Ошибка альбома: {e}")
        finally:
            for f in opened:
                f.close()
        bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=markup)
    else:
        bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=markup)

    # Удаляем исходный экран выбора
    try:
        bot.delete_message(chat_id, call.message.message_id)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_seed:"))
def quest_step_seed(call):
    """Показать окно подтверждения сохранения парольной фразы."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    step_id = int(parts[2])
    guide_id = parts[3]

    text = quest_steps.SEED_WARNING
    markup = quest_step_seed_kb(step_id, guide_id)

    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_complete:"))
def quest_step_complete(call):
    """Показать предупреждение о фразе после подтверждения создания кошелька."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)
    
    if step is None:
        return
    
    # Проверяем, не пройден ли уже
    if db.is_quest_step_completed(call.from_user.id, step_id):
        bot.answer_callback_query(call.id, "Этот этап уже пройден!", show_alert=True)
        return
    
    # Проверяем, прочитано ли предупреждение
    if not db.is_quest_warning_read(call.from_user.id):
        bot.answer_callback_query(
            call.id,
            "⚠️ Сначала прочтите важное примечание на экране Квеста",
            show_alert=True
        )
        return
    
    # Показываем предупреждение о фразе
    warning_text = step.get("guides", {}).get("android", {}).get("seed_warning")
    if not warning_text:
        # Если нет в guides, берём из корня этапа
        warning_text = step.get("seed_warning")
    
    if not warning_text:
        bot.answer_callback_query(call.id, "Предупреждение не найдено", show_alert=True)
        return
    
    markup = quest_seed_warning_kb(step_id)
    edit_or_send(call, warning_text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_final:"))
def quest_step_final(call):
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)
    if step is None:
        return

    db.mark_quest_step_completed(call.from_user.id, step_id)
    reward = step.get("reward_pzm", 0) or 0

    if reward > 0:
        db.add_pzm(call.from_user.id, reward)
        text = f"🎉 <b>Этап {step_id} пройден!</b>\n\n🎁 Награда: <b>+{reward} PZM</b>"
    else:
        text = f"✅ <b>Этап {step_id} пройден!</b>"   # без награды — без поздравления о PZM

    markup = types.InlineKeyboardMarkup(row_width=1)
    if quest_steps.get_step(step_id + 1):
        markup.add(types.InlineKeyboardButton(f"➡️ Этап {step_id + 1}", callback_data=f"new_quest:step_show:{step_id + 1}"))
    markup.add(types.InlineKeyboardButton("📋 К списку этапов", callback_data="academy:quest"))
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data == "academy:quest")
def academy_quest(call):
    """Показать экран Квеста с мотивирующим текстом."""
    bot.answer_callback_query(call.id)

    all_steps = quest_steps.get_all_steps()
    total_steps = 5

    quest_progress = 0
    for step_id in range(1, total_steps + 1):
        if db.is_quest_step_completed(call.from_user.id, step_id):
            quest_progress += 1

    quest_filled = "💜" * quest_progress
    quest_empty = "🤍" * (total_steps - quest_progress)

    warning_read = db.is_quest_warning_read(call.from_user.id)
    
    # Формируем текст (без финальной строки — она добавится в if/else)
    text = (
        "<b>Начните свой путь в мир PRIZM совершенно без риска</b> 💜\n\n"
        "Мы проведем вас по шагам и поможем сделать владение монетами безопасным и осознанным.\n\n"
        "Для полного понимания обязательно изучите <b>10 уникальных фактов о PRIZM</b> — там основа простыми словами. "
        "А здесь вас ждёт практика: короткий Квест из 5 шагов.\n\n"
        "🔹 Вы создадите личный кошелёк, активируете его и запустите Парамайнинг 💸\n"
        "🔹 Научитесь безопасно покупать и выводить монеты.\n"
        "🔹 В финале получите ценный подарок — <b>1100 PZM</b> 🎁\n\n"
        f"Ваш прогресс: <b>{quest_progress}/{total_steps}</b>\n"
        f"{quest_filled}{quest_empty}\n\n"
    )
    
    # Клавиатура
    markup = types.InlineKeyboardMarkup(row_width=1)

    if not warning_read:
        # Примечание не прочитано — показываем только его
        text += "Прочтите важное примечание и начнем с кошелька 👇"
        markup.add(
            types.InlineKeyboardButton(
                "⚠️ Важное примечание",
                callback_data="quest:show_warning"
            )
        )
    else:
        # Прочитано — показываем все этапы
        text += "Выберите этап, чтобы продолжить 👇"
        for step_id, step in all_steps.items():
            is_completed = db.is_quest_step_completed(call.from_user.id, step_id)
            if is_completed:
                markup.add(
                    types.InlineKeyboardButton(
                        f"✅ Этап {step_id}: {step['title']}",
                        callback_data=f"new_quest:step_show:{step_id}"
                    )
                )
            else:
                markup.add(
                    types.InlineKeyboardButton(
                        f"➡️ Этап {step_id}: {step['title']}",
                        callback_data=f"new_quest:step_show:{step_id}"
                    )
                )

    markup.add(
        types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:home")
    )

    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data == "quest:show_warning")
def quest_show_warning(call):
    """Показать примечание с экрана Квеста и отметить прочитанным."""
    bot.answer_callback_query(call.id)

    db.mark_quest_warning_read(call.from_user.id)

    step_1 = quest_steps.get_step(1)
    if step_1 is None or "warning" not in step_1:
        bot.answer_callback_query(call.id, "Предупреждение не найдено", show_alert=True)
        return

    warning_text = step_1["warning"]

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("✅ Понятно, продолжаем", callback_data="academy:quest")
    )

    edit_or_send(call, warning_text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_2_start_send:"))
def step_2_start_send(call):
    """Запуск процесса отправки адреса и ключа."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    step_id = int(parts[2])
    
    # Безопасно получаем guide_id. Если его нет (старая кнопка) — берём 'android' по умолчанию
    guide_id = parts[3] if len(parts) > 3 else "android" 

    text = (
        "Отлично! Теперь пришлите мне ваш <b>адрес кошелька</b>.\n\n"
        "Пришлите адрес в формате:\n"
        "<code>PRIZM-XXXX-XXXX-XXXX-XXXXX</code>\n\n"
        "<i>Просто отправьте его следующим сообщением в этот чат.</i>"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("❌ Отменить", callback_data="quest:cancel_input")
    )

    bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=markup)
    bot.register_next_step_handler(call.message, process_prizm_address, step_id, guide_id)


def process_prizm_address(message, step_id, guide_id):
    """Обработка полученного адреса."""
    if message.text and message.text.startswith('/'):
        bot.clear_step_handler_by_chat_id(message.chat.id)
        return

    address = message.text.strip()

    if not address.upper().startswith("PRIZM-") or len(address) < 15:
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton("❌ Отменить", callback_data="quest:cancel_input"))
        bot.send_message(
            message.chat.id,
            "❌ Неверный формат. Адрес должен выглядеть так:\n"
            "<code>PRIZM-XXXX-XXXX-XXXX-XXXXX</code>\n\nПопробуйте ещё раз:",
            parse_mode="HTML", reply_markup=markup
        )
        bot.register_next_step_handler(message, process_prizm_address, step_id, guide_id)
        return

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("❌ Отменить", callback_data="quest:cancel_input"))
    bot.send_message(
        message.chat.id,
        "✅ Адрес принят! Теперь пришлите <b>публичный ключ</b>.\n\n"
        "Это строка ровно из <b>64 символов</b> (буквы и цифры).",
        parse_mode="HTML", reply_markup=markup
    )
    bot.register_next_step_handler(message, process_prizm_pubkey, step_id, guide_id, address)


def process_prizm_pubkey(message, step_id, guide_id, address):
    """Обработка публичного ключа + ЭКРАН ОЖИДАНИЯ."""
    if message.text and message.text.startswith('/'):
        bot.clear_step_handler_by_chat_id(message.chat.id)
        return

    pubkey = message.text.strip()

    if len(pubkey) != 64:
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton("❌ Отменить", callback_data="quest:cancel_input"))
        bot.send_message(
            message.chat.id,
            f"❌ Публичный ключ должен содержать ровно 64 символа. Сейчас {len(pubkey)}.\n\n"
            "Проверьте, что скопировали полностью, и попробуйте ещё раз:",
            parse_mode="HTML", reply_markup=markup
        )
        bot.register_next_step_handler(message, process_prizm_pubkey, step_id, guide_id, address)
        return

    # Сохраняем данные + платформу
    db.save_prizm_data(message.from_user.id, address, pubkey)
    username = message.from_user.username or "без_username"
    db.save_quest_participant(message.from_user.id, username, prizm_wallet=address, platform=guide_id)

    # ЭКРАН А: ОЖИДАНИЕ
    text = (
        f"✅ <b>Данные приняты!</b>\n\n"
        f"Адрес: <code>{address}</code>\n"
        f"Публичный ключ: <code>{pubkey[:10]}...{pubkey[-10:]}</code>\n\n"
        f"Для активации кошелька бот отправит вам <b>5 PRIZM</b>, "
        f"а после подтверждения попросит вернуть <b>1 PRIZM</b> для проверки парольной фразы.\n\n"
        f"⏳ Ожидайте подтверждения, это может занять несколько минут."
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=quest_tx_pending_kb(step_id))


@bot.message_handler(commands=['cancel'])
def cancel_command(message):
    """Отменить текущий режим ожидания ввода."""
    bot.clear_step_handler_by_chat_id(message.chat.id)
    bot.send_message(
        message.chat.id,
        "❌ Действие отменено. Вы вернулись в главное меню.",
        reply_markup=main_menu_kb()
    )


@bot.callback_query_handler(func=lambda call: call.data == "quest:cancel_input")
def quest_cancel_input(call):
    """Отменить режим ввода и вернуться на экран Этапа 2."""
    bot.answer_callback_query(call.id)
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    
    # Возвращаемся на экран выбора платформы Этапа 2
    call.data = "new_quest:step_show:2"
    quest_step_show(call)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:tx_confirmed:"))
def quest_tx_confirmed(call):
    """ЭКРАН Б: Транзакция подтверждена."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])

    text = (
        "✅ <b>Транзакция подтверждена, 5 монет поступили на ваш баланс.</b>\n\n"
        "Теперь проверьте, правильно ли вы записали секретный ключ. Зайдите в свой кошелёк "
        "по парольной фразе и выполните тестовый перевод — отправьте <b>1 PZM</b> на адрес, "
        "с которого получили монеты:\n\n"
        f"<code>{BOT_PRIZM_ADDRESS}</code>\n\n"
        "Как только монета поступит, бот пришлёт вам подтверждение."
    )
    edit_or_send(call, text, quest_tx_confirmed_kb(step_id))


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:how_to_send:"))
def quest_how_to_send(call):
    """Кнопка 'Как отправить монету?' — по платформе пользователя."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])

    # Берём платформу из БД
    participant = db.get_quest_participant(call.from_user.id)
    platform = participant[1] if participant else "android"

    # Получаем инструкцию для этой платформы
    guide = quest_steps.get_how_to_send(platform)
    if guide is None:
        guide = quest_steps.get_how_to_send("android")

    text = f"<b>{guide['title']}</b>\n\n{guide['text']}"

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(
            "⬅️ Назад",
            callback_data=f"new_quest:tx_confirmed:{step_id}"
        )
    )

    # Отправка фото через _open_media (работает и с file_id, и с локальными файлами)
    screens = guide.get("screenshots") or []
    if len(screens) == 1:
        f = _open_media(screens[0])
        try:
            bot.send_photo(
                call.message.chat.id,
                photo=f if f else screens[0],
                caption=text,
                parse_mode="HTML",
                reply_markup=markup
            )
            try:
                bot.delete_message(call.message.chat.id, call.message.message_id)
            except Exception:
                pass
            return
        except Exception as e:
            print(f"⚠️ Ошибка фото how_to_send: {e}")
        finally:
            if f:
                f.close()

    # Если скрина нет — просто текст
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:forgot_phrase:"))
def quest_forgot_phrase(call):
    """Кнопка 'Забыл парольную фразу'."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])

    text = (
        "🔑 <b>Забыли парольную фразу?</b>\n\n"
        "К сожалению, восстановить парольную фразу <b>невозможно</b> — это особенность "
        "блокчейна. Никто, включая создателей PRIZM, не может её вернуть.\n\n"
        "⚠️ Если у вас нет сохранённой фразы — доступ к монетам на этом кошельке потерян.\n\n"
        "✅ <b>Что делать:</b> создайте новый кошелёк и обязательно сохраните фразу на бумаге "
        "(см. Этап 1). Старый кошелёк, к сожалению, восстановить не получится.\n\n"
        "Если есть вопросы — напишите в PRIZM-сообщество, там помогут."
    )

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(
            "💬 Помощь в PRIZM-сообществе",
            url="https://t.me/+Sh4sX_2niIQ2YzRi"
        )
    )
    markup.add(
        types.InlineKeyboardButton(
            "⬅️ Назад",
            callback_data=f"new_quest:tx_confirmed:{step_id}"
        )
    )
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:tx_pending:"))
def quest_tx_pending(call):
    """Кнопка 'Назад' → возврат к ожиданию."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])

    participant = db.get_quest_participant(call.from_user.id)
    address = participant[0] if participant else "не сохранён"

    text = (
        f"⏳ <b>Ожидание подтверждения транзакции</b>\n\n"
        f"Ваш адрес: <code>{address}</code>\n\n"
        f"Бот отправит вам 5 PRIZM, а после подтверждения попросит вернуть 1 PRIZM "
        f"для проверки парольной фразы.\n\n"
        f"Это может занять несколько минут."
    )
    edit_or_send(call, text, quest_tx_pending_kb(step_id))


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step3_methods:"))
def quest_step3_methods(call):
    """Промежуточный экран: два способа + выбор."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)
    if step is None:
        return

    text = step.get("methods_text") or "Выберите способ покупки 👇"
    markup = quest_step_choice_kb(
        step_id, step["guide_buttons"], step.get("extra_buttons"),
        back_callback=f"new_quest:step_show:{step_id}"   # назад → первый экран
    )
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step_3_start_send:"))
def step_3_start_send(call):
    """Запуск сбора TON-кошелька после покупки."""
    bot.answer_callback_query(call.id)
    parts = call.data.split(":")
    step_id = int(parts[2])
    guide_id = parts[3] if len(parts) > 3 else "mywallet"

    text = (
        "🎉 Поздравляем! Вы купили PRIZM!\n\n"
        "Теперь пришлите <b>адрес вашего TON-кошелька</b>, с которого вы совершали покупку.\n"
        "Он нужен нам для подтверждения транзакции.\n\n"
        "Формат: <code>UQ...</code> или <code>EQ...</code>\n\n"
        "<i>Отправьте его следующим сообщением.</i>"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("❌ Отменить", callback_data=f"new_quest:cancel3:{step_id}"))

    bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=markup)
    bot.register_next_step_handler(call.message, process_ton_wallet, step_id, guide_id)


def process_ton_wallet(message, step_id, guide_id):
    """Обработка TON-кошелька + завершение Этапа 3."""
    if message.text and message.text.startswith('/'):
        bot.clear_step_handler_by_chat_id(message.chat.id)
        return

    addr = message.text.strip()

    # Лёгкая проверка формата TON-адреса
    if not addr.startswith(("UQ", "EQ", "kQ", "0Q", "0:")) or len(addr) < 40:
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton("❌ Отменить", callback_data=f"new_quest:cancel3:{step_id}"))
        bot.send_message(
            message.chat.id,
            "❌ Не похоже на TON-адрес. Он начинается с <code>UQ</code> / <code>EQ</code> "
            "и содержит ~48 символов.\n\nПопробуйте ещё раз:",
            parse_mode="HTML", reply_markup=markup
        )
        bot.register_next_step_handler(message, process_ton_wallet, step_id, guide_id)
        return

    # Сохраняем TON-кошелёк (в users и в quest_participants)
    db.save_ton_wallet(message.from_user.id, addr)
    username = message.from_user.username or "без_username"
    db.save_quest_participant(message.from_user.id, username, ton_wallet=addr)

    # Отмечаем этап пройденным
    db.mark_quest_step_completed(message.from_user.id, step_id)

    text = (
        "✅ <b>Покупка подтверждена!</b>\n\n"
        f"Мы записали ваш TON-кошелёк:\n<code>{addr}</code>\n\n"
        "🎉 Вы прошли 3 этапа! У вас все замечательно получается!\n\n"
        "Остался один важный шаг — "
        "выведите монеты на личный кошелёк 👇"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("📋 Вернуться к Квесту", callback_data="academy:quest"))
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:cancel3:"))
def quest_cancel3(call):
    """Отмена ввода TON-кошелька → возврат к выбору способа."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    bot.clear_step_handler_by_chat_id(call.message.chat.id)

    step = quest_steps.get_step(step_id)
    text = step.get("methods_text") or "Выберите способ покупки 👇"
    markup = quest_step_choice_kb(
        step_id, step["guide_buttons"], step.get("extra_buttons"),
        back_callback=f"new_quest:step_show:{step_id}"
    )
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step4_done:"))
def quest_step4_done(call):
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    db.mark_quest_step_completed(call.from_user.id, step_id)

    text = (
        "✅ <b>Вывод подтверждён!</b>\n\n"
        "🎉 Вы прошли Этап 4.\n\n"
        "Остался последний шаг — завершающий пункт Квеста. Нажмите ниже 👇"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("➡️ Этап 5: завершающий пункт", callback_data="new_quest:step_show:5"))
    markup.add(types.InlineKeyboardButton("📋 Вернуться к Квесту", callback_data="academy:quest"))
    edit_or_send(call, text, markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:copy_gateway:"))
def quest_copy_gateway(call):
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.message.chat.id,
        "👇 Нажмите на адрес, чтобы скопировать:\n<code>ecurrex-prizm.ton</code>",
        parse_mode="HTML"
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:copy_myaddr:"))
def quest_copy_myaddr(call):
    bot.answer_callback_query(call.id)
    p = db.get_quest_participant(call.from_user.id)
    addr = p[0] if p and p[0] else None
    if addr:
        bot.send_message(call.message.chat.id, f"👇 Нажмите на адрес, чтобы скопировать:\n<code>{addr}</code>", parse_mode="HTML")
    else:
        bot.send_message(call.message.chat.id, "Адрес ещё не сохранён. Пройдите Этап 2 (активация), чтобы он появился здесь.")


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step5_message:"))
def quest_step5_message(call):
    """Готовое сообщение для сообщества (копируется одним тапом)."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    step = quest_steps.get_step(step_id)

    p = db.get_quest_participant(call.from_user.id)
    prizm = p[0] if p and p[0] else "PRIZM-XXXX-XXXX-XXXX-XXXXX"
    ton = p[2] if p and len(p) > 2 and p[2] else "UQ... (ваш TON-адрес)"

    msg = step.get("message_template", "").replace("{ton}", ton).replace("{prizm}", prizm)

    text = (
        "✍️ <b>Ваше готовое сообщение</b>\n\n"
        "Адреса кошельков взяты из пройденных вами этапов и автоматически "
        "подставлены в текст для удобства.\n\n"
        "Можете дописать пару слов от себя и рассказать, откуда о нас узнали — "
        "это ускорит выдачу Подарка и сделает нас чуть ближе 🤝\n\n"
        "<b>Нажмите на текст, чтобы скопировать его одним кликом:</b>\n\n"
        f"<pre>{msg}</pre>\n\n"
        "<b>Отправьте сообщение в чат сообщества, затем вернитесь и завершите Квест</b> 👇"
    )
    edit_or_send(call, text, quest_step5_message_kb(step_id))


@bot.callback_query_handler(func=lambda call: call.data.startswith("new_quest:step5_done:"))
def quest_step5_done(call):
    """Финал: Квест завершён."""
    bot.answer_callback_query(call.id)
    step_id = int(call.data.split(":")[2])
    db.mark_quest_step_completed(call.from_user.id, step_id)

    text = (
        "🎉 <b>Квест завершён!</b>\n\n"
        "Спасибо, что прошли весь путь! 🔥\n"
        "Мы проверим выполнение и в течение суток пришлём вам <b>1100 PRIZM</b> — "
        "о начислении сообщим в чате.\n\n"
        "📚 Если вы ещё не изучили все <b>10 фактов о PRIZM</b> — обязательно загляните "
        "в Академию! Там собрана основа и ответы на главные вопросы: что такое PRIZM, чем "
        "отличается от других криптовалют, какие у неё преимущества, реалии и перспективы.\n\n"
        "Теперь вы в сообществе, и наш с вами путь только начинается. Участвуйте "
        "в активностях бота и жизни комьюнити, делитесь с друзьями 🤝 Пусть они тоже пройдут Квест "
        "и откроют для себя мир перспективной криптовалюты PRIZM — без рсиков и с заботливой поддержкой! 💜"
    )

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("📚 10 фактов о PRIZM", callback_data="academy:facts_start"))
    markup.add(types.InlineKeyboardButton("💬 PRIZM-сообщество", url="https://t.me/+Sh4sX_2niIQ2YzRi"))
    markup.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="menu:home"))
    edit_or_send(call, text, markup)


import random

def load_predictions(filename="predictions.txt"):
    # одна строка в файле = одно предсказание
    with open(filename, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

@bot.message_handler(commands=['2027'])
def prediction_2027(message):
    try:
        predictions = load_predictions()
    except FileNotFoundError:
        bot.send_message(message.chat.id, "🎄 Файл с предсказаниями потерялся — скоро починю!")
        return

    text = random.choice(predictions)
    text = text.replace("{name}", message.from_user.first_name)
    bot.send_message(message.chat.id, f"🔮 Предсказание на 2027 год:\n\n{text}")


# Заглушки для кнопок, которые пока не реализованы
@bot.callback_query_handler(func=lambda call: call.data in (
    "academy:myths", "academy:paramining",
    "academy:glossary", "inst:buy", "inst:withdraw", "inst:sell",
    "profile:balance", "profile:stats", "ref:my_link", "ref:my_referrals",
    "ref:rules", "ref:stats", "ach:history",
    "wallet:ton", "wallet:prizm", "wallet:deposit", "wallet:withdraw",
    "buy:rate", "buy:chart", "buy:calc", "airdrop:promo", "airdrop:box",
    "help:ask", "help:commands", "help:about", "settings:lang_ru",
    "settings:notifications", "games:stub", "stub:final_test", "stub:password_memo"
))
def stub_handler(call):
    """Заглушка для кнопок, которые пока не реализованы."""
    bot.answer_callback_query(call.id, "🚧 Раздел в разработке", show_alert=True)


if __name__ == "__main__":
    logging.info("Бот запускается...")
    
    # Настраиваем список команд для обычных пользователей
    bot.set_my_commands([
        types.BotCommand("start", "Начать общение с ботом"),
        types.BotCommand("menu", "Главное меню"),
        types.BotCommand("reset", "Сбросить прогресс и начать заново"),
        types.BotCommand("help", "Помощь и информация"),
        types.BotCommand("profile", "Мой профиль и баланс"),
        types.BotCommand("cancel", "Отменить текущее действие"),
    ])
    
    bot.infinity_polling(timeout=20, long_polling_timeout=20)


@bot.message_handler(content_types=['video'])
def get_video_file_id(message):
    """Временная функция: получить file_id загруженного видео."""
    file_id = message.video.file_id
    print(f"🎬 VIDEO FILE_ID: {file_id}")
    bot.send_message(
        message.chat.id,
        f"✅ file_id сохранён в терминале:\n\n<code>{file_id}</code>",
        parse_mode="HTML"
    )


@bot.message_handler(content_types=['photo'])
def echo_photo_file_id(message):
    """Временный обработчик: присылает file_id для любого отправленного фото."""
    # Берём файл максимального размера (последний в списке)
    file_id = message.photo[-1].file_id
    
    # Выводим в терминал (чтобы точно скопировать)
    print(f"✅ НОВЫЙ FILE_ID: {file_id}")
    
    # Присылаем его тебе в чат
    bot.send_message(
        message.chat.id, 
        f"📋 Твой file_id:\n\n`{file_id}`", 
        parse_mode="Markdown"
    )



