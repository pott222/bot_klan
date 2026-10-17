import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, Router, F, types
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

# Загружаем настройки из .env
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID"))

# Твоя анкета (вопросы)
questionnaire_form = [
    "•1• ник/имя",
    "•2• возраст",
    "•3• есть возможность играть с войсом?(в дс)",
    "•4• за кого будете играть?(существа/туземец)"
]

router = Router()

class Registration(StatesGroup):
    answering = State()

# --- ЛОГИКА ПОЛЬЗОВАТЕЛЯ ---

@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.update_data(current_q_index=0, answers={})
    await state.set_state(Registration.answering)
    
    # Стартовое сообщение с шапкой анкеты
    await message.answer(
        "::АНКЕТА::\n"
        "×=======×\n\n"
        f"{questionnaire_form[0]}"
    )

@router.message(Registration.answering, F.text)
async def process_answers(message: types.Message, state: FSMContext):
    data = await state.get_data()
    index = data['current_q_index']
    answers = data['answers']
    
    current_question = questionnaire_form[index]
    answers[current_question] = message.text
    
    index += 1
    
    if index < len(questionnaire_form):
        # Задаем следующий вопрос
        await state.update_data(current_q_index=index, answers=answers)
        await message.answer(questionnaire_form[index])
    else:
        # Анкета закончена
        await state.clear()
        
        # Твое финальное сообщение с нижней рамкой
        await message.answer(
            "•Спасибо, что выбрали нас, приятной игры!•\n"
            "×==========================×\n\n"
            "✅ Анкета отправлена на проверку администратору. Ожидайте решения."
        )
        
        # Формируем текст заявки для админа
        application_text = f"📝 **Новая заявка от {message.from_user.full_name}** (@{message.from_user.username}):\n\n"
        for q, a in answers.items():
            application_text += f"**{q}**\n— {a}\n\n"
            
        # Создаем кнопки Принять/Отклонить с ID пользователя
        builder = InlineKeyboardBuilder()
        builder.button(text="✅ Принять", callback_data=f"decide_yes_{message.from_user.id}")
        builder.button(text="❌ Отклонить", callback_data=f"decide_no_{message.from_user.id}")
        builder.adjust(2)
            
        # Отправляем админу
        await message.bot.send_message(
            chat_id=ADMIN_ID, 
            text=application_text, 
            parse_mode="Markdown",
            reply_markup=builder.as_markup()
        )

# --- ЛОГИКА КНОПОК АДМИНА ---

@router.callback_query(F.data.startswith("decide_"))
async def process_decision(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    action = parts[1]
    user_id = int(parts[2])
    original_text = callback.message.text
    
    try:
        if action == "yes":
            # Создаем одноразовую ссылку в закрытый чат
            invite_link = await callback.bot.create_chat_invite_link(
                chat_id=TARGET_CHAT_ID,
                member_limit=1 # Ссылка сработает только 1 раз
            )
            
            await callback.bot.send_message(
                user_id, 
                "🎉 Ваша заявка одобрена! Добро пожаловать.\n\n"
                f"Вот ваша индивидуальная ссылка для вступления (сработает только 1 раз):\n{invite_link.invite_link}"
            )
            await callback.message.edit_text(original_text + "\n\n**СТАТУС:** ✅ ПРИНЯТ (ссылка выдана)")
            
        elif action == "no":
            await callback.bot.send_message(user_id, "❌ К сожалению, ваша заявка отклонена.")
            await callback.message.edit_text(original_text + "\n\n**СТАТУС:** ❌ ОТКЛОНЕН")
            
    except Exception as e:
        await callback.answer(f"Ошибка! Проверь, что бот добавлен в закрытый чат как админ.", show_alert=True)
        print(f"Ошибка: {e}")
        return
        
    await callback.answer()

# --- ЗАПУСК ---

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    
    print("Бот запущен. Нажмите Ctrl+C для остановки.")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())