MODERATOR_IDS = [1818025468]
TOKEN = "8496732754:AAH-2Bsy1u4c41JphqLiarZvhI468fJEmx4"
CHANNEL_IDS = [-1002843622958]
# Используется HTML для форматирования.
# %to_src_msg = Ссылка к исходному сообщению
# %сhannel_title = Название канала
# %channel_link = Cсылка на канал
# %vacancy_id = ID для каждой вакансии
MESSAGE = """
<b>Отправьте ваш отклик на вакансию</b>

VacancyID: %vacancy_id
Канал: <a href="%channel_link">%channel_title</a>
Вакансия: <a href="%to_src_msg"><b>Ссылка</b></a>

❗ Не отправляйте длинные отклики. Только основные данные
""".strip()