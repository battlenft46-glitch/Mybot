import asyncio
import logging
import sqlite3
import random
import time
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest

# ========== КОНФИГУРАЦИЯ ==========
BOT_TOKEN = "8395660188:AAHnNqRAyYm8fQ0xvocyY86byxdpPIxbBU0"
OWNER_ID = 6652192134  # ID владельца бота

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

# База данных
DB_NAME = "chat_stats_final.db"

# ========== КОНСТАНТЫ ==========

# Система рангов (0-4)
RANKS = {
    0: {"name": "👤 Участник", "emoji": "👤", "color": "#808080"},
    1: {"name": "🛡️ Модератор", "emoji": "🛡️", "color": "#4CAF50"},
    2: {"name": "⚡ Старший модератор", "emoji": "⚡", "color": "#2196F3"},
    3: {"name": "👑 Администратор", "emoji": "👑", "color": "#FF9800"},
    4: {"name": "🔥 Владелец", "emoji": "🔥", "color": "#F44336"}
}

# Допустимые команды для каждого ранга
RANK_PERMISSIONS = {
    0: [],  # Участник - нет прав
    1: ["warn", "mute", "unwarn", "unmute"],  # Модератор
    2: ["warn", "mute", "unwarn", "unmute", "kick"],  # Старший модератор
    3: ["warn", "mute", "unwarn", "unmute", "kick", "ban", "unban"],  # Администратор
    4: ["warn", "mute", "unwarn", "unmute", "kick", "ban", "unban", "setrank"]  # Владелец
}

# Длительности наказаний
MUTE_DURATIONS = {
    "1m": 60,           # 1 минута
    "10m": 600,         # 10 минут
    "1h": 3600,         # 1 час
    "1d": 86400,        # 1 день
    "1w": 604800,       # 1 неделя
    "1мин": 60,
    "10мин": 600,
    "1ч": 3600,
    "1д": 86400,
    "1н": 604800,
}

MAX_WARNS = 3

# ========== RP-КОМАНДЫ ==========

RP_ACTIONS = {
    "обнять": {
        "verbs": ["обнял(а)", "прижал(а) к груди", "затискал(а)", "задушил(а) в объятиях"],
        "emojis": ["🤗", "🫂", "💕", "❤️", "🥰"],
        "messages": [
            "{user1} обнял(а) {user2}! Так тепло! {emoji}",
            "{user1} крепко обнял(а) {user2}! {emoji}",
            "{user1} нежно обнял(а) {user2}! {emoji}",
            "{user1} затискал(а) {user2} в объятиях! {emoji}",
            "{user1} и {user2} обнимаются! {emoji}"
        ]
    },
    "убить": {
        "verbs": ["убил(а)", "прикончил(а)", "ликвидировал(а)", "отправил(а) на тот свет"],
        "emojis": ["🔪", "💀", "☠️", "⚰️", "🩸"],
        "messages": [
            "{user1} жестоко убил(а) {user2}! {emoji}",
            "{user1} прикончил(а) {user2}! RIP {emoji}",
            "{user1} отправил(а) {user2} на тот свет! {emoji}",
            "{user1} ликвидировал(а) {user2}! {emoji}",
            "Покойся с миром, {user2}! {user1} убил(а) тебя! {emoji}"
        ]
    },
    "поцеловать": {
        "verbs": ["поцеловал(а)", "чмокнул(а)", "расцеловал(а)", "засыпал(а) поцелуями"],
        "emojis": ["💋", "😘", "🥰", "❤️", "💏"],
        "messages": [
            "{user1} нежно поцеловал(а) {user2}! {emoji}",
            "{user1} страстно поцеловал(а) {user2}! {emoji}",
            "{user1} чмокнул(а) {user2} в щёчку! {emoji}",
            "{user1} и {user2} целуются! {emoji}",
            "💖 Поцелуй между {user1} и {user2}! {emoji}"
        ]
    },
    "сжечь": {
        "verbs": ["сжёг(сожгла)", "поджёг(подожгла)", "предал(а) огню", "испепелил(а)"],
        "emojis": ["🔥", "🌋", "😡", "💥", "🧨"],
        "messages": [
            "{user1} сжёг(сожгла) {user2} дотла! {emoji}",
            "{user1} поджёг(подожгла) {user2}! Горит! {emoji}",
            "Огонь! {user1} испепелил(а) {user2}! {emoji}",
            "{user1} предал(а) {user2} огню! {emoji}",
            "Пламя поглотило {user2} благодаря {user1}! {emoji}"
        ]
    },
    "расстрелять": {
        "verbs": ["расстрелял(а)", "застрелил(а)", "отстрелял(а)", "изрешетил(а) пулями"],
        "emojis": ["🔫", "💥", "🎯", "📯", "💣"],
        "messages": [
            "{user1} расстрелял(а) {user2}! {emoji}",
            "{user1} застрелил(а) {user2}! {emoji}",
            "Ба-бах! {user1} подстрелил(а) {user2}! {emoji}",
            "{user1} изрешетил(а) {user2} пулями! {emoji}",
            "Стрельба! {user1} попал(а) в {user2}! {emoji}"
        ]
    },
    "пожать_руку": {
        "verbs": ["пожал(а) руку", "поздоровался(ась) за руку", "рукопожал(а)", "дружески похлопал(а) по плечу"],
        "emojis": ["🤝", "🙌", "👋", "🫱", "🫲"],
        "messages": [
            "{user1} пожал(а) руку {user2}! {emoji}",
            "{user1} и {user2} обменялись рукопожатием! {emoji}",
            "Деловое рукопожатие между {user1} и {user2}! {emoji}",
            "{user1} крепко пожал(а) руку {user2}! {emoji}",
            "🤝 Дружеское рукопожатие! {user1} и {user2} {emoji}"
        ]
    },
    "кастрировать": {
        "verbs": ["кастрировал(а)", "лишил(а) мужского достоинства", "оскопил(а)", "провел(а) операцию"],
        "emojis": ["✂️", "⚠️", "🚫", "🔞", "😱"],
        "messages": [
            "Ой! {user1} кастрировал(а) {user2}! {emoji}",
            "{user1} лишил(а) {user2} мужского достоинства! {emoji}",
            "Жестоко! {user1} оскопил(а) {user2}! {emoji}",
            "Больно смотреть! {user1} провел(а) операцию над {user2}! {emoji}",
            "⚠️ Медицинское вмешательство! {user1} и {user2} {emoji}"
        ]
    },
    "уволить": {
        "verbs": ["уволил(а)", "выгнал(а) с работы", "расторг(ла) контракт", "освободил(а) от должности"],
        "emojis": ["💼", "📄", "🚪", "👔", "📉"],
        "messages": [
            "{user1} уволил(а) {user2}! {emoji}",
            "{user1} выгнал(а) {user2} с работы! {emoji}",
            "Карьера окончена! {user1} уволил(а) {user2}! {emoji}",
            "{user1} расторг(ла) контракт с {user2}! {emoji}",
            "👋 {user2} получил(а) расчёт от {user1}! {emoji}"
        ]
    }
}

# Алиасы для RP-команд (для работы без слеша)
RP_ALIASES = {
    "обнять": ["обнять", "обнимашки", "обними", "hug", "обняться"],
    "убить": ["убить", "убийство", "kill", "мочить", "прикончить"],
    "поцеловать": ["поцеловать", "поцелуй", "чмок", "kiss", "целовать"],
    "сжечь": ["сжечь", "поджечь", "burn", "огонь", "пламя"],
    "расстрелять": ["расстрелять", "застрелить", "shoot", "стрелять", "выстрелить"],
    "пожать_руку": ["пожать", "рукопожатие", "handshake", "поздороваться", "пожми"],
    "кастрировать": ["кастрировать", "кастрация", "castrate", "оскопить", "✂️"],
    "уволить": ["уволить", "увольнение", "fire", "выгнать", "расчёт"]
}

# Команды модерации (на русском и без слеша)
MOD_COMMANDS = {
    "варн": "warn",
    "пред": "warn",
    "предупреждение": "warn",
    "warn": "warn",
    
    "снятьварн": "unwarn",
    "разварн": "unwarn",
    "убратьварн": "unwarn",
    "снятьпред": "unwarn",
    "unwarn": "unwarn",
    
    "мут": "mute",
    "замутить": "mute",
    "заткнуть": "mute",
    "mute": "mute",
    
    "снятьмут": "unmute",
    "размут": "unmute",
    "размутить": "unmute",
    "разговорить": "unmute",
    "unmute": "unmute",
    
    "кик": "kick",
    "выгнать": "kick",
    "выкинуть": "kick",
    "kick": "kick",
    
    "бан": "ban",
    "забанить": "ban",
    "заблокировать": "ban",
    "ban": "ban",
    
    "разбан": "unban",
    "разбанить": "unban",
    "снятьбан": "unban",
    "unban": "unban",
    
    "варны": "warns",
    "предупреждения": "warns",
    "warns": "warns",
    
    "ранг": "setrank",
    "установитьранг": "setrank",
    "setrank": "setrank"
}

# ========== БАЗА ДАННЫХ ==========

def init_db():
    """Инициализация базы данных"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER,
        chat_id INTEGER,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        messages_count INTEGER DEFAULT 0,
        warns_count INTEGER DEFAULT 0,
        rank INTEGER DEFAULT 0,
        is_banned INTEGER DEFAULT 0,
        muted_until INTEGER DEFAULT 0,
        last_active TIMESTAMP,
        joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, chat_id)
    )
    ''')
    
    # Таблица чатов
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chats (
        chat_id INTEGER PRIMARY KEY,
        title TEXT,
        type TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Таблица сообщений
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        message_id INTEGER,
        chat_id INTEGER,
        user_id INTEGER,
        message_type TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Таблица наказаний
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS punishments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_id INTEGER,
        punisher_id INTEGER,
        punishment_type TEXT,
        reason TEXT,
        duration INTEGER,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        is_active INTEGER DEFAULT 1
    )
    ''')
    
    # Таблица RP-статистики
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS rp_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        from_user_id INTEGER,
        to_user_id INTEGER,
        action_type TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    print(f"✅ База данных '{DB_NAME}' инициализирована")

def save_message(chat_id: int, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
    """Сохранение сообщения в БД"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Сохраняем сообщение
    cursor.execute('''
    INSERT INTO messages (chat_id, user_id, message_type)
    VALUES (?, ?, 'text')
    ''', (chat_id, user_id))
    
    # Проверяем, есть ли пользователь в базе и какой у него ранг
    cursor.execute('''
    SELECT rank FROM users WHERE chat_id = ? AND user_id = ?
    ''', (chat_id, user_id))
    
    existing_user = cursor.fetchone()
    
    if not existing_user:
        # Если пользователя нет, создаем его
        cursor.execute('''
        INSERT INTO users (user_id, chat_id, username, first_name, last_name, joined_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (user_id, chat_id, username, first_name, last_name))
    else:
        # Если пользователь уже есть, обновляем только имя/юзернейм и счетчик сообщений
        cursor.execute('''
        UPDATE users 
        SET messages_count = messages_count + 1,
            last_active = CURRENT_TIMESTAMP,
            username = COALESCE(?, username),
            first_name = COALESCE(?, first_name),
            last_name = COALESCE(?, last_name)
        WHERE user_id = ? AND chat_id = ?
        ''', (username, first_name, last_name, user_id, chat_id))
    
    conn.commit()
    conn.close()

def save_rp_action(chat_id: int, from_user_id: int, to_user_id: int, action_type: str):
    """Сохранение RP-действия"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO rp_stats (chat_id, from_user_id, to_user_id, action_type)
    VALUES (?, ?, ?, ?)
    ''', (chat_id, from_user_id, to_user_id, action_type))
    
    conn.commit()
    conn.close()

def get_rp_stats(chat_id: int, user_id: int = None):
    """Получение RP-статистики"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    if user_id:
        # Статистика конкретного пользователя
        cursor.execute('''
        SELECT action_type, COUNT(*) as count
        FROM rp_stats 
        WHERE chat_id = ? AND from_user_id = ?
        GROUP BY action_type
        ORDER BY count DESC
        ''', (chat_id, user_id))
        
        stats = cursor.fetchall()
        total = sum(count for _, count in stats)
        
        return {
            'stats': stats,
            'total': total
        }
    else:
        # Общая статистика чата
        cursor.execute('''
        SELECT from_user_id, COUNT(*) as total_actions
        FROM rp_stats 
        WHERE chat_id = ?
        GROUP BY from_user_id
        ORDER BY total_actions DESC
        LIMIT 10
        ''', (chat_id,))
        
        top_users = cursor.fetchall()
        
        cursor.execute('''
        SELECT action_type, COUNT(*) as total
        FROM rp_stats 
        WHERE chat_id = ?
        GROUP BY action_type
        ORDER BY total DESC
        LIMIT 5
        ''', (chat_id,))
        
        top_actions = cursor.fetchall()
        
        return {
            'top_users': top_users,
            'top_actions': top_actions
        }

def save_chat(chat_id: int, title: str, chat_type: str):
    """Сохранение информации о чате"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT OR REPLACE INTO chats (chat_id, title, type)
    VALUES (?, ?, ?)
    ''', (chat_id, title, chat_type))
    
    conn.commit()
    conn.close()

async def get_user_rank(chat_id: int, user_id: int) -> int:
    """Получение ранга пользователя с проверкой прав в Telegram"""
    logger.info(f"Получение ранга для пользователя {user_id} в чате {chat_id}")
    
    # Владелец бота всегда имеет ранг 4
    if user_id == OWNER_ID:
        logger.info(f"Пользователь {user_id} - владелец бота, возвращаем ранг 4")
        set_user_rank(chat_id, user_id, 4)
        return 4
    
    # Проверяем в базе данных
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT rank FROM users WHERE chat_id = ? AND user_id = ?
    ''', (chat_id, user_id))
    
    result = cursor.fetchone()
    conn.close()
    
    # Если пользователь есть в базе и его ранг установлен (не None)
    if result and result[0] is not None:
        rank = result[0]
        logger.info(f"В базе найден ранг {rank} для пользователя {user_id}")
        # Если в базе уже установлен ранг владельца (4), возвращаем его
        if rank == 4:
            return 4
    
    # Проверяем права в Telegram
    try:
        logger.info(f"Запрашиваем информацию о пользователе {user_id} из Telegram API")
        member = await bot.get_chat_member(chat_id, user_id)
        logger.info(f"Статус пользователя {user_id}: {member.status}")
        
        if member.status == "creator":
            logger.info(f"Пользователь {user_id} - создатель чата, устанавливаем ранг 4")
            set_user_rank(chat_id, user_id, 4)
            return 4
        elif member.status == "administrator":
            logger.info(f"Пользователь {user_id} - администратор")
            # Проверяем права администратора
            if member.can_restrict_members and member.can_promote_members:
                logger.info(f"Пользователь {user_id} - полный администратор (ранг 3)")
                set_user_rank(chat_id, user_id, 3)
                return 3
            elif member.can_restrict_members:
                logger.info(f"Пользователь {user_id} - старший модератор (ранг 2)")
                set_user_rank(chat_id, user_id, 2)
                return 2
            else:
                logger.info(f"Пользователь {user_id} - модератор (ранг 1)")
                set_user_rank(chat_id, user_id, 1)
                return 1
    except Exception as e:
        logger.error(f"Ошибка при проверке прав пользователя {user_id} в чате {chat_id}: {e}")
        # Если не удалось проверить права, используем значение из базы или 0
        if result and result[0] is not None:
            return result[0]
        set_user_rank(chat_id, user_id, 0)
        return 0
    
    # Если пользователь не создатель и не администратор
    logger.info(f"Пользователь {user_id} - участник (ранг 0)")
    set_user_rank(chat_id, user_id, 0)
    return 0

def set_user_rank(chat_id: int, user_id: int, rank: int):
    """Установка ранга пользователя в БД"""
    logger.info(f"Установка ранга {rank} для пользователя {user_id} в чате {chat_id}")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Сначала проверяем, существует ли пользователь
    cursor.execute('''
    SELECT 1 FROM users WHERE chat_id = ? AND user_id = ?
    ''', (chat_id, user_id))
    
    exists = cursor.fetchone()
    
    if not exists:
        # Если пользователя нет, создаем его
        cursor.execute('''
        INSERT INTO users (user_id, chat_id, rank, joined_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ''', (user_id, chat_id, rank))
    else:
        # Если пользователь существует, обновляем его ранг
        cursor.execute('''
        UPDATE users SET rank = ? WHERE chat_id = ? AND user_id = ?
        ''', (rank, chat_id, user_id))
    
    conn.commit()
    conn.close()
    logger.info(f"Ранг {rank} успешно установлен для пользователя {user_id}")

async def update_admin_ranks(chat_id: int):
    """Обновление рангов всех администраторов в чате"""
    try:
        logger.info(f"Обновление рангов администраторов в чате {chat_id}")
        # Получаем список администраторов чата
        admins = await bot.get_chat_administrators(chat_id)
        logger.info(f"Найдено {len(admins)} администраторов")
        
        for admin in admins:
            user = admin.user
            rank = 0
            
            if admin.status == "creator":
                rank = 4
                logger.info(f"Создатель чата: {user.id} ({user.username or user.first_name}) - ранг 4")
            elif admin.status == "administrator":
                if admin.can_restrict_members and admin.can_promote_members:
                    rank = 3
                    logger.info(f"Администратор с полными правами: {user.id} - ранг 3")
                elif admin.can_restrict_members:
                    rank = 2
                    logger.info(f"Старший модератор: {user.id} - ранг 2")
                else:
                    rank = 1
                    logger.info(f"Модератор: {user.id} - ранг 1")
            
            # Устанавливаем ранг в БД
            set_user_rank(chat_id, user.id, rank)
            
            # Обновляем информацию о пользователе (без увеличения счетчика сообщений)
            add_user_to_db(
                chat_id, user.id,
                user.username,
                user.first_name,
                user.last_name
            )
        
        logger.info(f"Ранги администраторов в чате {chat_id} успешно обновлены")
    except Exception as e:
        logger.error(f"Ошибка при обновлении рангов администраторов в чате {chat_id}: {e}")

async def update_user_rank(chat_id: int, user_id: int):
    """Принудительное обновление ранга пользователя"""
    try:
        logger.info(f"Принудительное обновление ранга для пользователя {user_id}")
        member = await bot.get_chat_member(chat_id, user_id)
        
        if member.status == "creator":
            set_user_rank(chat_id, user_id, 4)
            return 4
        elif member.status == "administrator":
            if member.can_restrict_members and member.can_promote_members:
                set_user_rank(chat_id, user_id, 3)
                return 3
            elif member.can_restrict_members:
                set_user_rank(chat_id, user_id, 2)
                return 2
            else:
                set_user_rank(chat_id, user_id, 1)
                return 1
        else:
            set_user_rank(chat_id, user_id, 0)
            return 0
    except Exception as e:
        logger.error(f"Ошибка при обновлении ранга пользователя {user_id}: {e}")
        return None

def get_user_info(chat_id: int, user_id: int) -> Dict:
    """Получение информации о пользователе"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT 
        username, first_name, last_name,
        messages_count, warns_count, rank,
        is_banned, muted_until, last_active, joined_at
    FROM users 
    WHERE chat_id = ? AND user_id = ?
    ''', (chat_id, user_id))
    
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        return {}
    
    username, first_name, last_name, messages, warns, rank, is_banned, muted_until, last_active, joined_at = user
    
    # Формируем отображаемое имя
    display_name = ""
    if username and username != "None" and username != "null":
        display_name = f"@{username}"
    elif first_name or last_name:
        display_name = f"{first_name or ''} {last_name or ''}".strip()
    else:
        display_name = f"ID: {user_id}"
    
    return {
        'display_name': display_name,
        'username': username,
        'full_name': f"{first_name or ''} {last_name or ''}".strip(),
        'messages': messages or 0,
        'warns': warns or 0,
        'rank': rank or 0,
        'is_banned': bool(is_banned),
        'muted_until': muted_until or 0,
        'last_active': last_active,
        'joined_at': joined_at
    }

def add_punishment(chat_id: int, user_id: int, punisher_id: int, 
                   punishment_type: str, reason: str = "", duration: int = 0):
    """Добавление наказания в БД"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO punishments (chat_id, user_id, punisher_id, punishment_type, reason, duration)
    VALUES (?, ?, ?, ?, ?, ?)
    ''', (chat_id, user_id, punisher_id, punishment_type, reason, duration))
    
    # Обновляем счетчик предупреждений
    if punishment_type == "warn":
        cursor.execute('''
        UPDATE users 
        SET warns_count = COALESCE(warns_count, 0) + 1
        WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
    elif punishment_type == "unwarn":
        cursor.execute('''
        UPDATE users 
        SET warns_count = CASE WHEN COALESCE(warns_count, 0) > 0 THEN COALESCE(warns_count, 0) - 1 ELSE 0 END
        WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
    elif punishment_type == "mute":
        muted_until = int(time.time()) + duration if duration > 0 else 0
        cursor.execute('''
        UPDATE users 
        SET muted_until = ?
        WHERE chat_id = ? AND user_id = ?
        ''', (muted_until, chat_id, user_id))
    elif punishment_type == "unmute":
        cursor.execute('''
        UPDATE users 
        SET muted_until = 0
        WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
    
    conn.commit()
    conn.close()

def get_user_warns(chat_id: int, user_id: int) -> int:
    """Получение количества предупреждений пользователя"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT warns_count FROM users WHERE chat_id = ? AND user_id = ?
    ''', (chat_id, user_id))
    
    result = cursor.fetchone()
    conn.close()
    
    return result[0] if result else 0

def get_top_users(chat_id: int, limit: int = 10) -> List[Dict]:
    """Получение топа пользователей"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT 
        user_id, username, first_name, last_name,
        messages_count, rank, warns_count
    FROM users 
    WHERE chat_id = ? 
    ORDER BY messages_count DESC 
    LIMIT ?
    ''', (chat_id, limit))
    
    users = cursor.fetchall()
    conn.close()
    
    result = []
    for user in users:
        user_id, username, first_name, last_name, messages, rank, warns = user
        
        display_name = ""
        if username and username != "None" and username != "null":
            display_name = f"@{username}"
        elif first_name or last_name:
            display_name = f"{first_name or ''} {last_name or ''}".strip()
        else:
            display_name = f"ID: {user_id}"
        
        result.append({
            'user_id': user_id,
            'display_name': display_name,
            'messages': messages or 0,
            'rank': rank or 0,
            'warns': warns or 0
        })
    
    return result

def get_chat_stats(chat_id: int) -> Dict:
    """Получение статистики чата"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Общая статистика
    cursor.execute('''
    SELECT 
        COUNT(*) as total_messages,
        COUNT(DISTINCT user_id) as total_users
    FROM messages 
    WHERE chat_id = ?
    ''', (chat_id,))
    
    result = cursor.fetchone()
    
    stats = {
        'total_messages': result[0] if result[0] else 0,
        'total_users': result[1] if result[1] else 0
    }
    
    # Статистика за сегодня
    cursor.execute('''
    SELECT 
        COUNT(*) as today_messages,
        COUNT(DISTINCT user_id) as today_users
    FROM messages 
    WHERE chat_id = ? AND DATE(timestamp) = DATE('now')
    ''', (chat_id,))
    
    today = cursor.fetchone()
    stats['today_messages'] = today[0] if today[0] else 0
    stats['today_users'] = today[1] if today[1] else 0
    
    # Статистика наказаний
    cursor.execute('''
    SELECT 
        COUNT(*) as total_punishments,
        SUM(CASE WHEN punishment_type = 'warn' THEN 1 ELSE 0 END) as warns,
        SUM(CASE WHEN punishment_type = 'mute' THEN 1 ELSE 0 END) as mutes
    FROM punishments 
    WHERE chat_id = ?
    ''', (chat_id,))
    
    punishments = cursor.fetchone()
    stats['warns'] = punishments[1] if punishments[1] else 0
    stats['mutes'] = punishments[2] if punishments[2] else 0
    
    # RP статистика
    cursor.execute('''
    SELECT COUNT(*) as total_rp_actions
    FROM rp_stats 
    WHERE chat_id = ?
    ''', (chat_id,))
    
    rp_result = cursor.fetchone()
    stats['total_rp_actions'] = rp_result[0] if rp_result[0] else 0
    
    conn.close()
    return stats

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def format_duration(seconds: int) -> str:
    """Форматирование длительности"""
    if seconds == 0:
        return "навсегда"
    
    intervals = [
        ('неделя', 604800),
        ('день', 86400),
        ('час', 3600),
        ('минута', 60),
        ('секунда', 1)
    ]
    
    result = []
    for name, count in intervals:
        value = seconds // count
        if value:
            seconds -= value * count
            if value == 1:
                name = name.rstrip('а') if name.endswith('а') else name.rstrip('ы')
            elif value in [2, 3, 4]:
                if name == 'день':
                    name = 'дня'
                elif name == 'час':
                    name = 'часа'
                elif name == 'минута':
                    name = 'минуты'
                elif name == 'секунда':
                    name = 'секунды'
            result.append(f"{value} {name}")
    
    return ", ".join(result[:2])

async def check_permission(chat_id: int, user_id: int, command: str) -> bool:
    """Проверка разрешения на выполнение команды"""
    user_rank = await get_user_rank(chat_id, user_id)
    logger.info(f"Проверка разрешения: пользователь {user_id} (ранг {user_rank}) пытается выполнить команду '{command}'")
    allowed_commands = RANK_PERMISSIONS.get(user_rank, [])
    has_permission = command in allowed_commands
    logger.info(f"Разрешенные команды для ранга {user_rank}: {allowed_commands}, доступ: {has_permission}")
    return has_permission

def parse_user_id(text: str) -> Optional[int]:
    """Парсинг ID пользователя из текста"""
    try:
        if text.isdigit():
            return int(text)
        
        if 'id' in text.lower():
            parts = text.split()
            for part in parts:
                if part.isdigit() and len(part) > 5:
                    return int(part)
        
        import re
        numbers = re.findall(r'\d+', text)
        if numbers:
            for num in numbers:
                if len(num) > 5:
                    return int(num)
    except:
        pass
    return None

def get_rp_action_message(action_key: str, user1_name: str, user2_name: str) -> str:
    """Генерация случайного сообщения для RP-действия"""
    if action_key not in RP_ACTIONS:
        return f"{user1_name} что-то сделал(а) с {user2_name}"
    
    action_data = RP_ACTIONS[action_key]
    message_template = random.choice(action_data['messages'])
    emoji = random.choice(action_data['emojis'])
    
    return message_template.format(
        user1=user1_name,
        user2=user2_name,
        emoji=emoji
    )

async def get_user_display_name(chat_id: int, user_id: int) -> str:
    """Получение отображаемого имени пользователя из Telegram API"""
    try:
        # Пытаемся получить информацию о пользователе через API
        chat_member = await bot.get_chat_member(chat_id, user_id)
        user = chat_member.user
        
        if user.username:
            return f"@{user.username}"
        elif user.first_name or user.last_name:
            return f"{user.first_name or ''} {user.last_name or ''}".strip()
        else:
            return f"ID: {user_id}"
    except Exception as e:
        logger.error(f"Ошибка при получении информации о пользователе {user_id}: {e}")
        return f"ID: {user_id}"

def add_user_to_db(chat_id: int, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
    """Добавляет пользователя в базу, если его нет, без увеличения счетчика сообщений"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
    INSERT OR IGNORE INTO users (user_id, chat_id, username, first_name, last_name, joined_at)
    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (user_id, chat_id, username, first_name, last_name))
    conn.commit()
    conn.close()

# ========== КАСТОМНЫЙ ФИЛЬТР ДЛЯ КОМАНД БЕЗ СЛЕША ==========

class TextCommandFilter(BaseFilter):
    """Фильтр для команд без слеша"""
    def __init__(self):
        pass
    
    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        
        text = message.text.strip()
        
        # Убираем возможное упоминание бота в начале
        if text.startswith('@'):
            parts = text.split(maxsplit=1)
            if len(parts) > 1:
                text = parts[1]
        
        # Разделяем команду и аргументы
        parts = text.split(maxsplit=1)
        command = parts[0].lower()  # Приводим к нижнему регистру
        
        # Проверяем, является ли это командой модерации
        if command in MOD_COMMANDS:
            return True
        
        # Проверяем, является ли это RP-командой
        for action_key, aliases in RP_ALIASES.items():
            if command in aliases:
                return True
        
        return False

# ========== ОБРАБОТЧИК КОМАНД БЕЗ СЛЕША ==========

@dp.message(TextCommandFilter())
async def handle_command_without_slash(message: Message):
    """Обработка команд без слеша"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    text = message.text.strip()
    
    # Убираем возможное упоминание бота в начале
    if text.startswith('@'):
        parts = text.split(maxsplit=1)
        if len(parts) > 1:
            text = parts[1]
    
    # Разделяем команду и аргументы
    parts = text.split(maxsplit=1)
    command = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""
    
    # Проверяем, является ли это командой модерации
    if command in MOD_COMMANDS:
        command_type = MOD_COMMANDS[command]
        
        # Обрабатываем команды модерации
        if command_type == "warn":
            await process_warn_command(chat_id, user_id, message, args)
        elif command_type == "unwarn":
            await process_unwarn_command(chat_id, user_id, message, args)
        elif command_type == "mute":
            await process_mute_command(chat_id, user_id, message, args)
        elif command_type == "unmute":
            await process_unmute_command(chat_id, user_id, message, args)
        elif command_type == "kick":
            await process_kick_command(chat_id, user_id, message, args)
        elif command_type == "ban":
            await process_ban_command(chat_id, user_id, message, args)
        elif command_type == "unban":
            await process_unban_command(chat_id, user_id, message, args)
        elif command_type == "warns":
            await process_warns_command(chat_id, user_id, message, args)
        elif command_type == "setrank":
            await process_setrank_command(chat_id, user_id, message, args)
    
    # Проверяем, является ли это RP-командой
    else:
        for action_key, aliases in RP_ALIASES.items():
            if command in aliases:
                await handle_rp_command_without_slash(message, action_key, args)
                break

async def handle_rp_command_without_slash(message: Message, action_key: str, args: str = ""):
    """Обработка RP-команды без слеша"""
    chat_id = message.chat.id
    from_user_id = message.from_user.id
    
    # Получаем цель (target)
    target_id = None
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
    elif args:
        # Парсим аргументы
        target_id = parse_user_id(args)
    
    # Если цель не найдена
    if not target_id:
        action_name = action_key.replace('_', ' ')
        await message.answer(f"ℹ️ <b>Использование:</b>\n<code>{action_name} [@юзер/id]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Нельзя взаимодействовать с самим собой
    if target_id == from_user_id:
        responses = [
            "🤨 Зачем ты это делаешь с самим собой?",
            "😶 Странное поведение...",
            "🤔 Сам с собой взаимодействуешь?",
            "🙄 Немного неловкая ситуация...",
            "😅 Может найдёшь кого-то другого?"
        ]
        await message.answer(random.choice(responses))
        return
    
    # Добавляем пользователя в базу (если его нет)
    add_user_to_db(
        chat_id, from_user_id,
        message.from_user.username,
        message.from_user.first_name,
        message.from_user.last_name
    )
    
    # Если цель из reply, добавляем и ее в базу
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        add_user_to_db(
            chat_id, target_id,
            target_user.username,
            target_user.first_name,
            target_user.last_name
        )
    
    # Получаем отображаемые имена через Telegram API
    from_display = await get_user_display_name(chat_id, from_user_id)
    to_display = await get_user_display_name(chat_id, target_id)
    
    # Генерируем сообщение
    rp_message = get_rp_action_message(action_key, from_display, to_display)
    
    # Сохраняем действие в БД
    save_rp_action(chat_id, from_user_id, target_id, action_key)
    
    # Отправляем сообщение
    await message.answer(rp_message)

# ========== ФУНКЦИИ ДЛЯ ОБРАБОТКИ КОМАНД МОДЕРАЦИИ ==========

async def process_warn_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды варн"""
    logger.info(f"Обработка команды warn от пользователя {user_id} в чате {chat_id}")
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "warn"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>варн [ID] [причина]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
        reason = args or "Без причины"
        
        # Обновляем информацию о пользователе
        save_message(
            chat_id, target_id,
            target_user.username,
            target_user.first_name,
            target_user.last_name
        )
    else:
        parts = args.split(maxsplit=1)
        target_id = parse_user_id(parts[0])
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
        
        reason = parts[1] if len(parts) > 1 else "Без причины"
    
    # Проверяем, можем ли мы наказать этого пользователя
    target_rank = await get_user_rank(chat_id, target_id)
    user_rank = await get_user_rank(chat_id, user_id)
    
    logger.info(f"Ранг пользователя {user_id}: {user_rank}, ранг цели {target_id}: {target_rank}")
    
    if target_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете наказать пользователя с равным или высшим рангом!</b>")
        return
    
    # Получаем информацию о пользователях
    user_display = await get_user_display_name(chat_id, user_id)
    target_display = await get_user_display_name(chat_id, target_id)
    
    # Выдаем предупреждение
    add_punishment(chat_id, target_id, user_id, "warn", reason)
    
    # Получаем новое количество предупреждений
    warns_count = get_user_warns(chat_id, target_id)
    
    warn_text = ""
    if warns_count >= MAX_WARNS:
        try:
            await bot.ban_chat_member(chat_id=chat_id, user_id=target_id)
            add_punishment(chat_id, target_id, user_id, "ban", f"Автоматический бан за {MAX_WARNS} предупреждений")
            warn_text = f"⚠️ <b>Пользователь получил {warns_count}/{MAX_WARNS} предупреждений и был забанен!</b>"
        except Exception as e:
            warn_text = f"⚠️ <b>Пользователь получил {warns_count}/{MAX_WARNS} предупреждений!</b>\nНе удалось автоматически забанить. Забаньте вручную."
    else:
        warn_text = f"⚠️ <b>Пользователь получил предупреждение!</b>\nОсталось предупреждений до бана: <code>{MAX_WARNS - warns_count}</code>"
    
    warn_message = f"""
{warn_text}

<b>👤 Наказан:</b> <code>{target_display}</code>
<b>👮 Кто наказал:</b> <code>{user_display}</code>
<b>📝 Причина:</b> <i>{reason}</i>
<b>⚠️ Всего предупреждений:</b> <code>{warns_count}/{MAX_WARNS}</code>
    """
    
    await message.answer(warn_message)

async def process_unwarn_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды снятьварн"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "unwarn"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>снятьварн [ID]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
    else:
        target_id = parse_user_id(args)
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
    
    # Проверяем, можем ли мы наказать этого пользователя
    target_rank = await get_user_rank(chat_id, target_id)
    user_rank = await get_user_rank(chat_id, user_id)
    
    if target_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете снять предупреждение у пользователя с равным или высшим рангом!</b>")
        return
    
    # Получаем информацию о пользователях
    user_display = await get_user_display_name(chat_id, user_id)
    target_display = await get_user_display_name(chat_id, target_id)
    
    # Получаем текущее количество предупреждений
    warns_before = get_user_warns(chat_id, target_id)
    
    if warns_before <= 0:
        await message.answer(f"ℹ️ <b>У пользователя {target_display} нет предупреждений</b>")
        return
    
    # Снимаем предупреждение
    add_punishment(chat_id, target_id, user_id, "unwarn", "Снятие предупреждения")
    
    # Получаем новое количество предупреждений
    warns_after = get_user_warns(chat_id, target_id)
    
    unwarn_message = f"""
✅ <b>Предупреждение снято!</b>

<b>👤 С пользователя:</b> <code>{target_display}</code>
<b>👮 Кто снял:</b> <code>{user_display}</code>
<b>⚠️ Было/стало:</b> <code>{warns_before} → {warns_after}</code> предупреждений
<b>📊 Осталось до бана:</b> <code>{MAX_WARNS - warns_after}</code>
    """
    
    await message.answer(unwarn_message)

async def process_mute_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды мут"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "mute"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>мут [ID] [время] [причина]</code>\nИли ответьте на сообщение\n\nДоступное время: 1m, 10m, 1h, 1d, 1w")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
        mute_args = args or "1h"
        
        # Обновляем информацию о пользователе
        save_message(
            chat_id, target_id,
            target_user.username,
            target_user.first_name,
            target_user.last_name
        )
    else:
        parts = args.split(maxsplit=1)
        target_id = parse_user_id(parts[0])
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
        
        mute_args = parts[1] if len(parts) > 1 else ""
    
    # Парсим время мута и причину
    if mute_args:
        parts = mute_args.split(maxsplit=1)
        duration_str = parts[0].lower()
        reason = parts[1] if len(parts) > 1 else "Без причины"
    else:
        duration_str = "1h"
        reason = "Без причины"
    
    duration = MUTE_DURATIONS.get(duration_str, 3600)  # По умолчанию 1 час
    
    # Проверяем, можем ли мы наказать этого пользователя
    target_rank = await get_user_rank(chat_id, target_id)
    user_rank = await get_user_rank(chat_id, user_id)
    
    if target_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете наказать пользователя с равным или высшим рангом!</b>")
        return
    
    # Получаем информацию о пользователях
    user_display = await get_user_display_name(chat_id, user_id)
    target_display = await get_user_display_name(chat_id, target_id)
    
    try:
        # Пытаемся замутить пользователя
        until_date = int(time.time()) + duration
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=target_id,
            permissions=types.ChatPermissions(
                can_send_messages=False,
                can_send_media_messages=False,
                can_send_polls=False,
                can_send_other_messages=False,
                can_add_web_page_previews=False,
                can_change_info=False,
                can_invite_users=False,
                can_pin_messages=False
            ),
            until_date=until_date
        )
        
        # Сохраняем в БД
        add_punishment(chat_id, target_id, user_id, "mute", reason, duration)
        
        mute_message = f"""
🔇 <b>Пользователь получил мут!</b>

<b>👤 Наказан:</b> <code>{target_display}</code>
<b>👮 Кто наказал:</b> <code>{user_display}</code>
<b>⏰ Длительность:</b> <code>{format_duration(duration)}</code>
<b>📝 Причина:</b> <i>{reason}</i>
<b>📅 До:</b> <code>{datetime.fromtimestamp(until_date).strftime('%d.%m.%Y %H:%M')}</code>
        """
        
        await message.answer(mute_message)
        
    except TelegramBadRequest as e:
        await message.answer(f"❌ <b>Ошибка:</b> Не удалось замутить пользователя. Проверьте права бота.")
    except Exception as e:
        await message.answer(f"❌ <b>Произошла ошибка:</b> {str(e)}")

async def process_unmute_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды снятьмут"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "unmute"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>снятьмут [ID]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
    else:
        target_id = parse_user_id(args)
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
    
    # Получаем информацию о пользователе
    target_display = await get_user_display_name(chat_id, target_id)
    
    try:
        # Снимаем ограничения
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=target_id,
            permissions=types.ChatPermissions(
                can_send_messages=True,
                can_send_media_messages=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
                can_change_info=False,
                can_invite_users=False,
                can_pin_messages=False
            )
        )
        
        # Сохраняем в БД
        add_punishment(chat_id, target_id, user_id, "unmute", "Снятие мута")
        
        await message.answer(f"🔊 <b>Мут снят с пользователя {target_display}</b>")
        
    except Exception as e:
        await message.answer(f"❌ <b>Произошла ошибка:</b> {str(e)}")

async def process_kick_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды кик"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "kick"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>кик [ID] [причина]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
        reason = args or "Без причины"
    else:
        parts = args.split(maxsplit=1)
        target_id = parse_user_id(parts[0])
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
        
        reason = parts[1] if len(parts) > 1 else "Без причины"
    
    # Проверяем, можем ли мы наказать этого пользователя
    target_rank = await get_user_rank(chat_id, target_id)
    user_rank = await get_user_rank(chat_id, user_id)
    
    if target_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете кикнуть пользователя с равным или высшим рангом!</b>")
        return
    
    # Получаем информацию о пользователях
    user_display = await get_user_display_name(chat_id, user_id)
    target_display = await get_user_display_name(chat_id, target_id)
    
    try:
        # Кикаем пользователя
        await bot.ban_chat_member(chat_id=chat_id, user_id=target_id, until_date=int(time.time()) + 60)
        await bot.unban_chat_member(chat_id=chat_id, user_id=target_id)
        
        kick_message = f"""
👢 <b>Пользователь кикнут!</b>

<b>👤 Наказан:</b> <code>{target_display}</code>
<b>👮 Кто наказал:</b> <code>{user_display}</code>
<b>📝 Причина:</b> <i>{reason}</i>
        """
        
        await message.answer(kick_message)
        
    except TelegramBadRequest as e:
        await message.answer(f"❌ <b>Ошибка:</b> Не удалось кикнуть пользователя. Проверьте права бота.")
    except Exception as e:
        await message.answer(f"❌ <b>Произошла ошибка:</b> {str(e)}")

async def process_ban_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды бан"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "ban"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>бан [ID] [причина]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
        reason = args or "Без причины"
    else:
        parts = args.split(maxsplit=1)
        target_id = parse_user_id(parts[0])
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
        
        reason = parts[1] if len(parts) > 1 else "Без причины"
    
    # Проверяем, можем ли мы наказать этого пользователя
    target_rank = await get_user_rank(chat_id, target_id)
    user_rank = await get_user_rank(chat_id, user_id)
    
    if target_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете забанить пользователя с равным или высшим рангом!</b>")
        return
    
    # Получаем информацию о пользователях
    user_display = await get_user_display_name(chat_id, user_id)
    target_display = await get_user_display_name(chat_id, target_id)
    
    try:
        # Баним пользователя
        await bot.ban_chat_member(chat_id=chat_id, user_id=target_id)
        
        ban_message = f"""
🚫 <b>Пользователь забанен!</b>

<b>👤 Наказан:</b> <code>{target_display}</code>
<b>👮 Кто наказал:</b> <code>{user_display}</code>
<b>📝 Причина:</b> <i>{reason}</i>
        """
        
        await message.answer(ban_message)
        
    except TelegramBadRequest as e:
        await message.answer(f"❌ <b>Ошибка:</b> Не удалось забанить пользователя. Проверьте права бота.")
    except Exception as e:
        await message.answer(f"❌ <b>Произошла ошибка:</b> {str(e)}")

async def process_unban_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды разбан"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "unban"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>разбан [ID]</code>")
        return
    
    target_id = parse_user_id(args)
    
    if not target_id:
        await message.answer("❌ <b>Неверный ID пользователя!</b>")
        return
    
    # Получаем информацию о пользователе
    target_display = await get_user_display_name(chat_id, target_id)
    
    try:
        # Разбаниваем пользователя
        await bot.unban_chat_member(chat_id=chat_id, user_id=target_id, only_if_banned=True)
        
        await message.answer(f"✅ <b>Пользователь {target_display} разбанен!</b>")
        
    except TelegramBadRequest as e:
        await message.answer(f"❌ <b>Ошибка:</b> Не удалось разбанить пользователя.")
    except Exception as e:
        await message.answer(f"❌ <b>Произошла ошибка:</b> {str(e)}")

async def process_warns_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды варны"""
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "warn"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args and not message.reply_to_message:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>варны [ID]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
    else:
        target_id = parse_user_id(args)
        
        if not target_id:
            await message.answer("❌ <b>Неверный ID пользователя!</b>")
            return
    
    # Получаем информацию о пользователе
    target_display = await get_user_display_name(chat_id, target_id)
    
    # Получаем количество предупреждений
    warns_count = get_user_warns(chat_id, target_id)
    
    warns_message = f"""
⚠️ <b>Предупреждения пользователя {target_display}</b>

<b>📊 Количество варнов:</b> <code>{warns_count}/{MAX_WARNS}</code>
<b>📈 До бана осталось:</b> <code>{MAX_WARNS - warns_count}</code> предупреждений
    """
    
    if warns_count == 0:
        warns_message += "\n✅ У пользователя нет предупреждений!"
    elif warns_count >= MAX_WARNS:
        warns_message += f"\n🚫 Пользователь должен быть забанен! ({warns_count}/{MAX_WARNS})"
    
    await message.answer(warns_message)

async def process_setrank_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды ранг"""
    logger.info(f"Обработка команды setrank от пользователя {user_id} с аргументами: {args}")
    
    # Проверяем разрешения
    if not await check_permission(chat_id, user_id, "setrank"):
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    # Проверяем аргументы
    if not args:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>ранг [ID] [0-4]</code>\n\n0 - Участник\n1 - Модератор\n2 - Старший модератор\n3 - Администратор\n4 - Владелец")
        return
    
    parts = args.split()
    if len(parts) < 2:
        await message.answer("❌ <b>Недостаточно аргументов!</b>\nИспользуйте: <code>ранг [ID] [ранг]</code>")
        return
    
    target_id = parse_user_id(parts[0])
    
    if not target_id:
        await message.answer("❌ <b>Неверный ID пользователя!</b>")
        return
    
    try:
        new_rank = int(parts[1])
        if new_rank < 0 or new_rank > 4:
            raise ValueError
    except ValueError:
        await message.answer("❌ <b>Неверный ранг!</b>\nДоступные ранги: 0-4")
        return
    
    # Получаем ранг текущего пользователя
    user_rank = await get_user_rank(chat_id, user_id)
    logger.info(f"Ранг пользователя, устанавливающего ранг: {user_rank}")
    
    # Проверяем, может ли пользователь установить такой ранг
    if user_rank < 4 and new_rank >= user_rank:
        await message.answer("❌ <b>Вы не можете установить ранг, равный или выше вашего!</b>")
        return
    
    # Устанавливаем ранг в БД
    set_user_rank(chat_id, target_id, new_rank)
    
    target_display = await get_user_display_name(chat_id, target_id)
    rank_name = RANKS.get(new_rank, RANKS[0])["name"]
    
    await message.answer(f"✅ <b>Ранг пользователя {target_display} установлен на {rank_name}</b>")
    logger.info(f"Ранг {new_rank} успешно установлен для пользователя {target_id}")

# ========== ОБРАБОТЧИКИ КОМАНД СО СЛЕШЕМ ==========

@dp.message(CommandStart())
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    welcome_text = """
🤖 <b>Привет! Я бот для модерации и RP-взаимодействий!</b>

📚 Используйте /help для просмотра всех команд
"""
    
    await message.answer(welcome_text)

@dp.message(Command("top"))
async def cmd_top(message: Message):
    """Топ пользователей по сообщениям"""
    chat_id = message.chat.id
    
    top_users = get_top_users(chat_id, limit=10)
    
    if not top_users:
        await message.answer("📭 <b>В чате пока нет статистики сообщений.</b>")
        return
    
    text = f"🏆 <b>Топ активных пользователей:</b>\n\n"
    
    for i, user in enumerate(top_users, 1):
        rank_emoji = RANKS.get(user['rank'], RANKS[0])["emoji"]
        text += f"{i}. {rank_emoji} <code>{user['display_name']}</code>\n"
        text += f"   📊 Сообщений: <b>{user['messages']}</b>\n"
        
        if user['warns'] > 0:
            text += f"   ⚠️ Варнов: <b>{user['warns']}</b>\n"
        
        text += "\n"
    
    await message.answer(text)

@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    """Статистика чата"""
    chat_id = message.chat.id
    
    # Сохраняем информацию о чате
    save_chat(chat_id, message.chat.title, message.chat.type)
    
    # Получаем статистику
    stats = get_chat_stats(chat_id)
    
    stats_text = f"""
📊 <b>Статистика чата:</b> <code>{message.chat.title}</code>

<b>📈 Активность:</b>
📨 Всего сообщений: <code>{stats['total_messages']}</code>
👥 Всего участников: <code>{stats['total_users']}</code>
📊 Сегодня: <code>{stats['today_messages']}</code> сообщений от <code>{stats['today_users']}</code> юзеров

<b>⚖️ Модерация:</b>
 ⚠️ Всего варнов: <code>{stats['warns']}</code>
🔇 Муты: <code>{stats['mutes']}</code>

<b>🎮 RP-активность:</b>
🎭 RP-действий: <code>{stats['total_rp_actions']}</code>
"""
    
    await message.answer(stats_text)

@dp.message(Command("myinfo"))
async def cmd_myinfo(message: Message):
    """Информация о пользователе"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Получаем информацию о пользователе
    user_info = get_user_info(chat_id, user_id)
    
    if not user_info:
        # Если пользователя нет в базе, добавляем его
        save_message(
            chat_id, user_id,
            message.from_user.username,
            message.from_user.first_name,
            message.from_user.last_name
        )
        user_info = get_user_info(chat_id, user_id)
    
    # Получаем ранг пользователя
    user_rank = await get_user_rank(chat_id, user_id)
    rank_data = RANKS.get(user_rank, RANKS[0])
    rank_name = rank_data["name"]
    
    info_text = f"""
👤 <b>Информация о пользователе:</b>

<b>📝 Имя:</b> <code>{user_info['display_name']}</code>
<b>{rank_name}</b>

<b>📊 Активность:</b>
 📨 Сообщений: <code>{user_info['messages']}</code>
 ⚠️ Предупреждений: <code>{user_info['warns']}/{MAX_WARNS}</code>
"""
    
    # Добавляем информацию о статусе
    if user_info['is_banned']:
        info_text += "\n🚫 <b>Заблокирован в этом чате</b>"
    elif user_info['muted_until'] and user_info['muted_until'] > time.time():
        mute_until = datetime.fromtimestamp(user_info['muted_until']).strftime('%d.%m.%Y %H:%M')
        info_text += f"\n🔇 <b>Замучен до:</b> <code>{mute_until}</code>"
    
    await message.answer(info_text)

@dp.message(Command("rpstats"))
async def cmd_rpstats(message: Message, command: CommandObject = None):
    """RP-статистика"""
    chat_id = message.chat.id
    
    # Проверяем, запрашивается ли статистика конкретного пользователя
    target_id = None
    if command and command.args:
        target_id = parse_user_id(command.args)
    
    if target_id:
        # Статистика конкретного пользователя
        user_info = get_user_info(chat_id, target_id)
        if not user_info:
            await message.answer("❌ <b>Пользователь не найден в базе данных.</b>")
            return
        
        rp_stats = get_rp_stats(chat_id, target_id)
        
        if not rp_stats['stats']:
            await message.answer(f"📭 <b>У пользователя {user_info['display_name']} нет RP-статистики.</b>")
            return
        
        text = f"🎮 <b>RP-статистика пользователя {user_info['display_name']}:</b>\n\n"
        text += f"📊 Всего действий: <b>{rp_stats['total']}</b>\n\n"
        
        for action_type, count in rp_stats['stats'][:10]:
            action_name = action_type.replace('_', ' ')
            text += f"• <b>{action_name}</b>: <code>{count}</code> раз\n"
    
    else:
        # Общая статистика чата
        rp_stats = get_rp_stats(chat_id)
        
        if not rp_stats['top_users']:
            await message.answer("📭 <b>В чате еще не было RP-взаимодействий.</b>")
            return
        
        text = "🎮 <b>Общая RP-статистика чата:</b>\n\n"
        
        text += "<b>🏆 Топ пользователей:</b>\n"
        for i, (user_id, total_actions) in enumerate(rp_stats['top_users'][:10], 1):
            user_info = get_user_info(chat_id, user_id)
            display_name = user_info['display_name'] if user_info else f"ID: {user_id}"
            text += f"{i}. <code>{display_name}</code> - <b>{total_actions}</b> действий\n"
        
        text += "\n<b>🔥 Самые популярные действия:</b>\n"
        for i, (action_type, count) in enumerate(rp_stats['top_actions'][:5], 1):
            action_name = action_type.replace('_', ' ')
            text += f"{i}. <b>{action_name}</b> - <code>{count}</code> раз\n"
    
    await message.answer(text)

@dp.message(Command("update_admins"))
async def cmd_update_admins(message: Message):
    """Команда для обновления рангов администраторов"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Проверяем разрешения
    user_rank = await get_user_rank(chat_id, user_id)
    if user_rank < 3:
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    await update_admin_ranks(chat_id)
    await message.answer("✅ <b>Ранги администраторов обновлены!</b>")

@dp.message(Command("update_rank"))
async def cmd_update_rank(message: Message, command: CommandObject = None):
    """Обновление ранга пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Проверяем разрешения
    user_rank = await get_user_rank(chat_id, user_id)
    if user_rank < 3:
        await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
        return
    
    if not command or not command.args:
        await message.answer("ℹ️ <b>Использование:</b>\n<code>/update_rank [ID пользователя]</code>")
        return
    
    target_id = parse_user_id(command.args)
    if not target_id:
        await message.answer("❌ <b>Неверный ID пользователя!</b>")
        return
    
    # Обновляем ранг
    new_rank = await update_user_rank(chat_id, target_id)
    
    if new_rank is None:
        await message.answer("❌ <b>Не удалось обновить ранг пользователя</b>")
        return
    
    target_display = await get_user_display_name(chat_id, target_id)
    rank_name = RANKS.get(new_rank, RANKS[0])["name"]
    
    await message.answer(f"✅ <b>Ранг пользователя {target_display} обновлен на {rank_name}</b>")

# ========== RP-КОМАНДЫ СО СЛЕШЕМ ==========

async def handle_rp_command(message: Message, command: CommandObject, action_key: str):
    """Общий обработчик RP-команд со слешем"""
    chat_id = message.chat.id
    from_user_id = message.from_user.id
    
    # Получаем цель (target)
    target_id = None
    
    # Проверяем reply сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        target_id = target_user.id
    elif command and command.args:
        # Парсим аргументы
        target_id = parse_user_id(command.args)
    
    # Если цель не найдена
    if not target_id:
        action_name = action_key.replace('_', ' ')
        await message.answer(f"ℹ️ <b>Использование:</b>\n<code>/{action_name} [@юзер/id]</code>\nИли ответьте на сообщение пользователя")
        return
    
    # Нельзя взаимодействовать с самим собой
    if target_id == from_user_id:
        responses = [
            "🤨 Зачем ты это делаешь с самим собой?",
            "😶 Странное поведение...",
            "🤔 Сам с собой взаимодействуешь?",
            "🙄 Немного неловкая ситуация...",
            "😅 Может найдёшь кого-то другого?"
        ]
        await message.answer(random.choice(responses))
        return
    
    # Добавляем пользователя в базу (если его нет)
    add_user_to_db(
        chat_id, from_user_id,
        message.from_user.username,
        message.from_user.first_name,
        message.from_user.last_name
    )
    
    # Если цель из reply, добавляем и ее в базу
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        add_user_to_db(
            chat_id, target_id,
            target_user.username,
            target_user.first_name,
            target_user.last_name
        )
    
    # Получаем отображаемые имена через Telegram API
    from_display = await get_user_display_name(chat_id, from_user_id)
    to_display = await get_user_display_name(chat_id, target_id)
    
    # Генерируем сообщение
    rp_message = get_rp_action_message(action_key, from_display, to_display)
    
    # Сохраняем действие в БД
    save_rp_action(chat_id, from_user_id, target_id, action_key)
    
    # Отправляем сообщение
    await message.answer(rp_message)

@dp.message(Command("обнять"))
async def cmd_hug(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "обнять")

@dp.message(Command("убить"))
async def cmd_kill(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "убить")

@dp.message(Command("поцеловать"))
async def cmd_kiss(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "поцеловать")

@dp.message(Command("сжечь"))
async def cmd_burn(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "сжечь")

@dp.message(Command("расстрелять"))
async def cmd_shoot(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "расстрелять")

@dp.message(Command("пожать_руку"))
async def cmd_handshake(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "пожать_руку")

@dp.message(Command("кастрировать"))
async def cmd_castrate(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "кастрировать")

@dp.message(Command("уволить"))
async def cmd_fire(message: Message, command: CommandObject):
    await handle_rp_command(message, command, "уволить")

# ========== КОМАНДЫ МОДЕРАЦИИ СО СЛЕШЕМ ==========

@dp.message(Command("warn"))
async def cmd_warn_slash(message: Message, command: CommandObject):
    await process_warn_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("unwarn"))
async def cmd_unwarn_slash(message: Message, command: CommandObject):
    await process_unwarn_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("mute"))
async def cmd_mute_slash(message: Message, command: CommandObject):
    await process_mute_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("unmute"))
async def cmd_unmute_slash(message: Message, command: CommandObject):
    await process_unmute_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("kick"))
async def cmd_kick_slash(message: Message, command: CommandObject):
    await process_kick_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("ban"))
async def cmd_ban_slash(message: Message, command: CommandObject):
    await process_ban_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("unban"))
async def cmd_unban_slash(message: Message, command: CommandObject):
    await process_unban_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("warns"))
async def cmd_warns_slash(message: Message, command: CommandObject):
    await process_warns_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("setrank"))
async def cmd_setrank_slash(message: Message, command: CommandObject):
    await process_setrank_command(message.chat.id, message.from_user.id, message, command.args or "")

@dp.message(Command("help"))
async def cmd_help(message: Message):
    """Помощь по командам"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    user_rank = await get_user_rank(chat_id, user_id)
    
    help_text = "📚 <b>Доступные команды:</b>\n\n"
    
    # Общие команды для всех
    help_text += "<b>👤 Для всех:</b>\n"
    help_text += "• /start - Начать работу с ботом\n"
    help_text += "• /help - Показать это сообщение\n"
    help_text += "• /top - Топ активных пользователей\n"
    help_text += "• /stats - Статистика чата\n"
    help_text += "• /myinfo - Ваша статистика\n"
    help_text += "• /rpstats - RP-статистика\n"
    help_text += "• /id - Узнать свой ID\n"
    help_text += "• /update_admins - Обновить ранги администраторов (админы)\n"
    help_text += "• /update_rank [ID] - Обновить ранг пользователя (админы)\n\n"
    
    # RP-команды
    help_text += "<b>🎮 RP-команды (можно писать без /):</b>\n"
    rp_commands_list = list(RP_ACTIONS.keys())[:5]
    for cmd in rp_commands_list:
        action_name = cmd.replace('_', ' ')
        help_text += f"• {action_name} [юзер] - {RP_ACTIONS[cmd]['messages'][0].split('!')[0]}\n"
    help_text += "• ... и другие (всего 8 действий)\n\n"
    
    # Команды модерации (только для тех, у кого есть права)
    if user_rank > 0:
        help_text += "<b>⚙️ Команды модерации (можно писать без /):</b>\n"
        
        if user_rank >= 1:
            help_text += "• варн [юзер] [причина] - Выдать предупреждение\n"
            help_text += "• мут [юзер] [время] - Замутить\n"
            help_text += "• снятьварн [юзер] - Снять предупреждение\n"
            help_text += "• снятьмут [юзер] - Снять мут\n"
        
        if user_rank >= 2:
            help_text += "• кик [юзер] [причина] - Кикнуть\n"
        
        if user_rank >= 3:
            help_text += "• бан [юзер] [причина] - Забанить\n"
            help_text += "• разбан [юзер] - Разбанить\n"
        
        if user_rank >= 4:
            help_text += "• ранг [юзер] [0-4] - Установить ранг\n"
    
    help_text += "\n<i>💡 Спасибо за внимание!</i>"
    
    await message.answer(help_text)

@dp.message(Command("id"))
async def cmd_id(message: Message):
    """Показать ID пользователя"""
    user = message.from_user
    chat_id = message.chat.id
    
    text = f"""
👤 <b>Информация о пользователе:</b>

<b>🆔 Ваш ID:</b> <code>{user.id}</code>
<b>📝 Имя:</b> <code>{user.first_name or ''} {user.last_name or ''}</code>
<b>🔗 Username:</b> <code>@{user.username}</code> (если есть)
<b>💬 Chat ID:</b> <code>{chat_id}</code>
"""
    
    await message.answer(text)

# ========== ОБРАБОТЧИК ВСЕХ СООБЩЕНИЙ ==========

@dp.message()
async def collect_message_stats(message: Message):
    """Сбор статистики всех сообщений"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Сохраняем информацию о чате
    save_chat(chat_id, message.chat.title, message.chat.type)
    
    # Сохраняем сообщение в статистику
    save_message(
        chat_id=chat_id,
        user_id=user_id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        last_name=message.from_user.last_name
    )
    
    # Проверяем, не замучен ли пользователь
    user_info = get_user_info(chat_id, user_id)
    if user_info and user_info.get('muted_until', 0) > time.time():
        try:
            await message.delete()
            mute_until = datetime.fromtimestamp(user_info['muted_until']).strftime('%d.%m.%Y %H:%M')
            warning = await message.answer(f"🔇 <b>Вы замучены до {mute_until}!</b>")
            await asyncio.sleep(5)
            await warning.delete()
        except:
            pass

# ========== ОСНОВНАЯ ФУНКЦИЯ ==========

async def main():
    """Основная функция запуска бота"""
    # Инициализируем базу данных
    init_db()
    
    print("🤖 Бот запускается...")
    print(f"🔗 База данных: {DB_NAME}")
    print(f"👑 Владелец бота: {OWNER_ID}")
    print("🚀 Бот готов к работе!")
    
    # Запускаем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())