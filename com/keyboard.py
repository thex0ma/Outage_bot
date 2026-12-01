from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


queue_codes = {
    "1.1", "1.2",
    "2.1", "2.2",
    "3.1", "3.2",
    "4.1", "4.2",
    "5.1", "5.2",
    "6.1", "6.2",
}




def get_main_menu(is_owner: bool = False):
    keyboard = [
        [
            KeyboardButton(text='⚡ Графік відключення світла'),
        ],
        [
            KeyboardButton(text='👥 Змінити чергу'),
            KeyboardButton(text='🔔 Нагадування'),
        ],
    ]

    if is_owner:
        keyboard.append([KeyboardButton(text="🛠 Панель розробника")])

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        input_field_placeholder='Оберіть дію',
    )


main_menu = get_main_menu()

queue = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='1.1 черга', callback_data='q1.1'),
            InlineKeyboardButton(text='1.2 черга', callback_data='q1.2'),
        ],
        [
            InlineKeyboardButton(text='2.1 черга', callback_data='q2.1'),
            InlineKeyboardButton(text='2.2 черга', callback_data='q2.2'),
        ],
        [
            InlineKeyboardButton(text='3.1 черга', callback_data='q3.1'),
            InlineKeyboardButton(text='3.2 черга', callback_data='q3.2'),
        ],
        [
            InlineKeyboardButton(text='4.1 черга', callback_data='q4.1'),
            InlineKeyboardButton(text='4.2 черга', callback_data='q4.2'),
        ],
        [
            InlineKeyboardButton(text='5.1 черга', callback_data='q5.1'),
            InlineKeyboardButton(text='5.2 черга', callback_data='q5.2'),
        ],
        [
            InlineKeyboardButton(text='6.1 черга', callback_data='q6.1'),
            InlineKeyboardButton(text='6.2 черга', callback_data='q6.2'),
        ],
    ])

dev_select = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='Завантажити логи', callback_data='dlogs', style='danger')
        ],
        [
            InlineKeyboardButton(text='Усі користувачі бота', callback_data='dusers', style='danger')
        ]
    ])