import asyncio
import com.keyboard as kb
import scripts.main as sc
from aiogram import F 
from aiogram.types import Message, CallbackQuery
from aiogram import Router
from aiogram.filters import Command, CommandStart
from com.utills import *


router = Router()

@router.message(CommandStart())
async def start_command(message: Message):
    await message.answer(start, reply_markup=kb.main_menu)
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)
    
@router.callback_query(F.data.startswith('q'))
async def queue_selection(callback: CallbackQuery):
    queue = callback.data[1:]
    schedule = sc.get_text_schedule(queue)
    await callback.answer()
    await callback.message.answer(f'Графік відключення для {queue}:\n{schedule}')
    
@router.message(F.text == '👥 Змінити чергу')
async def show_schedule(message: Message):
    await message.answer('Обери свою чергу та будь в курсі 💡', reply_markup=kb.queue)