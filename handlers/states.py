from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    choosing_language = State()
    choosing_level = State()
    choosing_subject = State()


class AdminStates(StatesGroup):
    # Dars qo'shish wizard
    waiting_lesson_video = State()
    wizard_subject = State()
    wizard_level = State()
    wizard_title = State()
    wizard_lesson_number = State()  # faqat "boshqa raqam" tanlanganda

    # Quiz
    waiting_quiz_lesson_id = State()
    waiting_quiz_text = State()

    # Broadcast
    waiting_broadcast_text = State()

    # Kanal ulash
    waiting_channel_forward = State()
    waiting_channel_subject = State()
    waiting_channel_level = State()

    # Fan qo'shish
    waiting_subject_name = State()


class SettingsStates(StatesGroup):
    change_language = State()
    change_level = State()
    change_subject = State()
