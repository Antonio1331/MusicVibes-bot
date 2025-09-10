import asyncio
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import sqlite3
import random

# Импорт конфига
from config import BOT_TOKEN, SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, DONATE_URL

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Инициализация Spotify
sp = None
if SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET:
    sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET))

# БД подключение
conn = sqlite3.connect('users.db')
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, favorite_genre TEXT)''')
conn.commit()

# Статические плейлисты
STATIC_PLAYLISTS = {
    'rock': ['Nirvana - Smells Like Teen Spirit', 'Linkin Park - Numb', 'Foo Fighters - Everlong'],
    'pop': ['Dua Lipa - Levitating', 'The Weeknd - Blinding Lights', 'Billie Eilish - Bad Guy'],
    'study': ['Lo-Fi Study - Chill Beats', 'Focus Flow - Instrumental', 'Calm Piano - Study Vibes'],
    'electronic': ['Daft Punk - Get Lucky', 'Calvin Harris - This Is What You Came For', 'Avicii - Wake Me Up'],
    'hiphop': ['Drake - Hotline Bling', 'Kanye West - Stronger', 'Travis Scott - Sicko Mode'],
    'classical': ['Beethoven - Moonlight Sonata', 'Vivaldi - Four Seasons', 'Mozart - Eine Kleine Nachtmusik']
}

GENRES = list(STATIC_PLAYLISTS.keys())
GENRES_PER_PAGE = 6

# Состояния
class Form(StatesGroup):
    custom_genre = State()
    artist_name = State()

# Inline-меню
def get_genre_menu(page=0):
    start_idx = page * GENRES_PER_PAGE
    end_idx = start_idx + GENRES_PER_PAGE
    current_genres = GENRES[start_idx:end_idx]
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for i in range(0, len(current_genres), 2):
        row = [
            InlineKeyboardButton(text=current_genres[i].capitalize(), callback_data=f"genre_{current_genres[i]}")
        ]
        if i + 1 < len(current_genres):
            row.append(InlineKeyboardButton(text=current_genres[i+1].capitalize(), callback_data=f"genre_{current_genres[i+1]}"))
        keyboard.inline_keyboard.append(row)
    
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="Свой жанр ✍️", callback_data="custom_genre"),
        InlineKeyboardButton(text="Рекомендации 🎵", callback_data="recommend")
    ])
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"page_{page-1}"))
    if end_idx < len(GENRES):
        nav_buttons.append(InlineKeyboardButton(text="Дальше ➡️", callback_data=f"page_{page+1}"))
    if nav_buttons:
        keyboard.inline_keyboard.append(nav_buttons)
    
    keyboard.inline_keyboard.append([InlineKeyboardButton(text="Поддержать @MusicVibes 💸", url=DONATE_URL)])
    return keyboard

# Обработчик /start
@dp.message(Command('start'))
async def send_welcome(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    cursor.execute("SELECT favorite_genre FROM users WHERE user_id=?", (user_id,))
    fav = cursor.fetchone()
    welcome_text = "Привет! Я @MusicVibes 🎶\nЛови крутые плейлисты! Выбери жанр или действие!"
    if fav:
        welcome_text += f"\nТвой любимый жанр: {fav[0]}"
    await message.reply(welcome_text, reply_markup=get_genre_menu())
    await state.clear()

# Обработчик жанров и пагинации
@dp.callback_query(lambda c: c.data.startswith('page_') or c.data.startswith('genre_'))
async def process_genre_selection(callback: types.CallbackQuery):
    if callback.data.startswith('page_'):
        page = int(callback.data.replace('page_', ''))
        await callback.message.edit_reply_markup(reply_markup=get_genre_menu(page))
    else:
        genre = callback.data.replace('genre_', '')
        user_id = callback.from_user.id
        
        cursor.execute("INSERT OR REPLACE INTO users (user_id, favorite_genre) VALUES (?, ?)", (user_id, genre))
        conn.commit()
        
        tracks = []
        if sp:
            try:
                results = sp.search(q=f'genre:{genre}', type='track', limit=5)
                tracks = [f"{track['artists'][0]['name']} - {track['name']} (https://open.spotify.com/track/{track['id']})" for track in results['tracks']['items']]
            except:
                tracks = STATIC_PLAYLISTS.get(genre, [])
        else:
            tracks = STATIC_PLAYLISTS.get(genre, [])
        
        playlist_text = f"Плейлист для '{genre}' от @MusicVibes:\n" + ('\n'.join(tracks) if tracks else "Треки не найдены.")
        playlist_text += "\n\nНравится? Поддержи @MusicVibes за 50 руб! (Affiliate: https://spotify.com/premium?ref=your_affiliate)"
        await callback.message.answer(playlist_text, reply_markup=get_genre_menu())
    
    await callback.answer()

# Обработчик "Свой жанр"
@dp.callback_query(lambda c: c.data == 'custom_genre')
async def start_custom_genre(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Введи жанр (например, джаз, k-pop):")
    await state.set_state(Form.custom_genre)
    await callback.answer()

# Обработчик ввода жанра
@dp.message(Form.custom_genre)
async def process_custom_genre(message: types.Message, state: FSMContext):
    genre = message.text.lower().strip()
    user_id = message.from_user.id
    
    cursor.execute("INSERT OR REPLACE INTO users (user_id, favorite_genre) VALUES (?, ?)", (user_id, genre))
    conn.commit()
    
    tracks = []
    if sp:
        try:
            results = sp.search(q=f'genre:{genre}', type='track', limit=5)
            tracks = [f"{track['artists'][0]['name']} - {track['name']} (https://open.spotify.com/track/{track['id']})" for track in results['tracks']['items']]
        except:
            tracks = random.choice(list(STATIC_PLAYLISTS.values()))
    else:
        tracks = random.choice(list(STATIC_PLAYLISTS.values()))
    
    playlist_text = f"Плейлист для '{genre}' от @MusicVibes:\n" + ('\n'.join(tracks) if tracks else "Треки не найдены.")
    playlist_text += "\n\nНравится? Поддержи @MusicVibes за 50 руб! (Affiliate: https://spotify.com/premium?ref=your_affiliate)"
    await message.reply(playlist_text, reply_markup=get_genre_menu())
    await state.clear()

# Обработчик "Рекомендации"
@dp.callback_query(lambda c: c.data == 'recommend')
async def start_recommend(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Введи имя артиста (например, Nirvana):")
    await state.set_state(Form.artist_name)
    await callback.answer()

# Обработчик ввода артиста
@dp.message(Form.artist_name)
async def process_artist_name(message: types.Message, state: FSMContext):
    artist = message.text.strip()
    tracks = []
    if sp:
        try:
            results = sp.search(q=artist, type='artist', limit=1)
            if results['artists']['items']:
                artist_id = results['artists']['items'][0]['id']
                recs = sp.recommendations(seed_artists=[artist_id], limit=5)
                tracks = [f"{track['artists'][0]['name']} - {track['name']} (https://open.spotify.com/track/{track['id']})" for track in recs['tracks']]
        except:
            tracks = random.choice(list(STATIC_PLAYLISTS.values()))
    else:
        tracks = random.choice(list(STATIC_PLAYLISTS.values()))
    
    rec_text = f"Рекомендации для '{artist}' от @MusicVibes:\n" + ('\n'.join(tracks) if tracks else "Треки не найдены.")
    rec_text += "\n\nНравится? Поддержи @MusicVibes за 50 руб! (Affiliate: https://spotify.com/premium?ref=your_affiliate)"
    await message.reply(rec_text, reply_markup=get_genre_menu())
    await state.clear()

# Запуск
async def main():
    await bot.set_webhook(url="")
    from background import keep_alive
    keep_alive()
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())