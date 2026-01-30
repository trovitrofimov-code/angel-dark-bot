import asyncio
import sqlite3
import logging
import os
from datetime import datetime

from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен бота из переменных окружения Railway
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬТЕ_ВАШ_ТОКЕН_ЗДЕСЬ")

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Создаем роутер
router = Router()
dp.include_router(router)

# Состояния
class Form(StatesGroup):
    admin_tag = State()
    complaint = State()
    tech_problem = State()

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    
    # Таблица администраторов
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS admins (
        user_id INTEGER PRIMARY KEY,
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Таблица жалоб
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        admin_username TEXT,
        description TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Таблица технических проблем
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS tech_problems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        description TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    logger.info("✅ База данных инициализирована")

# Проверка администратора
def is_admin(user_id: int) -> bool:
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM admins WHERE user_id = ?", (user_id,))
    result = cursor.fetchone() is not None
    conn.close()
    return result

# Клавиатуры
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='Жалоба на админа')],
            [KeyboardButton(text='Тех проблема')]
        ],
        resize_keyboard=True
    )

def get_admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='📋 Список жалоб'), KeyboardButton(text='🔧 Тех проблемы')],
            [KeyboardButton(text='👥 Список админов'), KeyboardButton(text='➕ Добавить админа')],
            [KeyboardButton(text='📊 Статистика')],
            [KeyboardButton(text='Главное меню')]
        ],
        resize_keyboard=True
    )

def get_back_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text='Назад')]],
        resize_keyboard=True
    )

# Команда /start
@router.message(Command("start"))
async def cmd_start(message: Message):
    welcome_text = """Привет ангелочек!🤍
Добро пожаловать в тех. поддержку бота «Ангел тьмы».
Чем мы можем помочь?"""
    
    # Добавляем первого пользователя как админа (ЗАМЕНИТЕ ID НА СВОЙ!)
    YOUR_TELEGRAM_ID = 123456789  # ⚠️ ЗАМЕНИТЕ ЭТОТ НОМЕР НА ВАШ ID!
    if message.from_user.id == YOUR_TELEGRAM_ID:
        conn = sqlite3.connect('bot_database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (message.from_user.id,))
        conn.commit()
        conn.close()
        await message.answer("👑 Вы добавлены как администратор!")
    
    if is_admin(message.from_user.id):
        await message.answer("👑 Добро пожаловать в панель администратора!", reply_markup=get_admin_keyboard())
    else:
        await message.answer(welcome_text, reply_markup=get_main_keyboard())

# Главное меню
@router.message(F.text.in_(["Главное меню", "Назад"]))
async def main_menu(message: Message, state: FSMContext):
    await state.clear()
    if is_admin(message.from_user.id):
        await message.answer("👑 Панель администратора", reply_markup=get_admin_keyboard())
    else:
        await message.answer("Главное меню", reply_markup=get_main_keyboard())

# Жалоба на админа
@router.message(F.text == "Жалоба на админа")
async def complaint_start(message: Message, state: FSMContext):
    text = """📝 *ЖАЛОБА НА АДМИНИСТРАТОРА*

Введите тег админа (например: @username):"""
    
    await state.set_state(Form.admin_tag)
    await message.answer(text, reply_markup=get_back_keyboard(), parse_mode='Markdown')

# Тех проблема
@router.message(F.text == "Тех проблема")
async def tech_problem_start(message: Message, state: FSMContext):
    text = """🔧 *ТЕХНИЧЕСКАЯ ПРОБЛЕМА*

Опишите проблему:"""
    
    await state.set_state(Form.tech_problem)
    await message.answer(text, reply_markup=get_back_keyboard(), parse_mode='Markdown')

# Обработка тега админа
@router.message(Form.admin_tag)
async def process_admin_tag(message: Message, state: FSMContext):
    if message.text and not message.text.startswith('/'):
        await state.update_data(admin_tag=message.text)
        await state.set_state(Form.complaint)
        await message.answer("📝 *Теперь опишите нарушение:*", parse_mode='Markdown')
    else:
        await message.answer("❌ Пожалуйста, введите тег админа")

# Обработка жалобы
@router.message(Form.complaint)
async def process_complaint(message: Message, state: FSMContext):
    if message.text and not message.text.startswith('/'):
        data = await state.get_data()
        admin_tag = data.get('admin_tag', '')
        
        # Сохраняем жалобу
        conn = sqlite3.connect('bot_database.db')
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO complaints (user_id, admin_username, description) VALUES (?, ?, ?)",
            (message.from_user.id, admin_tag, message.text)
        )
        conn.commit()
        conn.close()
        
        await message.answer(
            "✅ *Жалоба отправлена! Мы рассмотрим её в ближайшее время.*",
            reply_markup=get_main_keyboard(),
            parse_mode='Markdown'
        )
        await state.clear()
    else:
        await message.answer("❌ Пожалуйста, опишите нарушение")

# Обработка тех проблемы
@router.message(Form.tech_problem)
async def process_tech_problem(message: Message, state: FSMContext):
    if message.text and not message.text.startswith('/'):
        # Сохраняем проблему
        conn = sqlite3.connect('bot_database.db')
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO tech_problems (user_id, description) VALUES (?, ?)",
            (message.from_user.id, message.text)
        )
        conn.commit()
        conn.close()
        
        await message.answer(
            "✅ *Проблема зарегистрирована! Мы постараемся исправить её как можно скорее.*",
            reply_markup=get_main_keyboard(),
            parse_mode='Markdown'
        )
        await state.clear()
    else:
        await message.answer("❌ Пожалуйста, опишите проблему")

# Админ: список жалоб
@router.message(F.text == "📋 Список жалоб")
async def show_complaints(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, user_id, admin_username, description FROM complaints WHERE status='pending' LIMIT 10")
    complaints = cursor.fetchall()
    conn.close()
    
    if not complaints:
        await message.answer("📭 Нет ожидающих жалоб")
        return
    
    text = "📋 *Ожидающие жалобы:*\n\n"
    for comp in complaints:
        text += f"🆔 {comp[0]}\n👤 От: {comp[1]}\n🛡 На: {comp[2]}\n📝 {comp[3][:50]}...\n\n"
    
    await message.answer(text, parse_mode='Markdown')

# Админ: список проблем
@router.message(F.text == "🔧 Тех проблемы")
async def show_problems(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, user_id, description FROM tech_problems WHERE status='pending' LIMIT 10")
    problems = cursor.fetchall()
    conn.close()
    
    if not problems:
        await message.answer("📭 Нет ожидающих проблем")
        return
    
    text = "🔧 *Ожидающие проблемы:*\n\n"
    for prob in problems:
        text += f"🆔 {prob[0]}\n👤 От: {prob[1]}\n📝 {prob[2][:50]}...\n\n"
    
    await message.answer(text, parse_mode='Markdown')

# Админ: список админов
@router.message(F.text == "👥 Список админов")
async def show_admins(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, added_at FROM admins")
    admins = cursor.fetchall()
    conn.close()
    
    text = "👥 *Администраторы:*\n\n"
    for i, admin in enumerate(admins, 1):
        text += f"{i}. ID: `{admin[0]}`\n   Добавлен: {admin[1][:10]}\n"
    
    await message.answer(text, parse_mode='Markdown')

# Админ: добавить админа
@router.message(F.text == "➕ Добавить админа")
async def add_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    await message.answer("📝 Для добавления админа отправьте команду:\n`/addadmin ID_пользователя`\n\nНапример: /addadmin 123456789")

@router.message(Command("addadmin"))
async def cmd_addadmin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    try:
        user_id = int(message.text.split()[1])
        conn = sqlite3.connect('bot_database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (user_id,))
        conn.commit()
        conn.close()
        await message.answer(f"✅ Пользователь {user_id} добавлен в администраторы")
    except:
        await message.answer("❌ Использование: /addadmin ID_пользователя")

# Админ: статистика
@router.message(F.text == "📊 Статистика")
async def show_stats(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав!")
        return
    
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='pending'")
    pending_complaints = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM tech_problems WHERE status='pending'")
    pending_problems = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM admins")
    admin_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM complaints")
    total_complaints = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM tech_problems")
    total_problems = cursor.fetchone()[0]
    
    conn.close()
    
    text = (
        f"📊 *Статистика:*\n\n"
        f"📋 Жалобы:\n"
        f"   ⏳ Ожидает: {pending_complaints}\n"
        f"   📈 Всего: {total_complaints}\n\n"
        f"🔧 Проблемы:\n"
        f"   ⏳ Ожидает: {pending_problems}\n"
        f"   📈 Всего: {total_problems}\n\n"
        f"👥 Админов: {admin_count}"
    )
    
    await message.answer(text, parse_mode='Markdown')

# Запуск бота
async def main():
    # Инициализируем БД
    init_db()
    
    logger.info("=" * 50)
    logger.info("🤖 Бот 'Ангел Тьмы' запущен на Railway!")
    logger.info("=" * 50)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
