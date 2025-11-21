try:
    import logging
    import asyncio
    from rich.logging import RichHandler
    from aiogram import Bot, Dispatcher, F
    from aiogram.types import (
        InlineKeyboardMarkup,
        InlineKeyboardButton,
        ChatPermissions,
    )
    from aiogram.exceptions import TelegramBadRequest, TelegramUnauthorizedError
    from config import CHANNEL_IDS, TOKEN, MODERATOR_IDS, MESSAGE
except Exception as e:
    print(f"Error importing modules: {e}")
    raise

logging.basicConfig(
    level=logging.WARNING,
    format="%(name)s > %(message)s",
    handlers=[
        RichHandler(
            show_level=True, show_path=False, show_time=False, rich_tracebacks=True
        )
    ],
)

log = logging.getLogger("tlog")
log.propagate = False
log.setLevel(logging.DEBUG)
logHandler = RichHandler(
    show_level=True, show_path=False, show_time=False, rich_tracebacks=True
)
logHandler.setFormatter(logging.Formatter("%(message)s"))
log.addHandler(logHandler)

bot = Bot(TOKEN)
dp = Dispatcher()
sendPost_msg = None

channels_titleId = {}
channels_idUsername = {}


async def get_channels():
    for cid in CHANNEL_IDS:
        try:
            chat = await bot.get_chat(chat_id=cid)
            channels_titleId[chat.title] = cid
            channels_idUsername[cid] = chat.username
        except TelegramBadRequest:
            log.warning(f"Недоступен канал {cid}")
        except Exception as e:
            log.exception(f"Ошибка получения канала {cid}")
            log.debug(e)


@dp.message(F.text.startswith("/start "))
async def referal_handler(message):
    channel_id = message.text.split(" ")[1].split("_")[0]
    message_id = message.text.split(" ")[1].split("_")[1]
    try:
        await message.answer(
            text=MESSAGE.replace("%vacancy_id", channel_id + "_" + message_id)
            .replace(
                "%to_src_msg",
                f"https://t.me/{channels_idUsername[int(channel_id)]}/{message_id}",
            )
            .replace(
                "%channel_link", f"https://t.me/{channels_idUsername[int(channel_id)]}"
            )
            .replace(
                "%channel_title",
                next(
                    (
                        name
                        for name, cid in channels_titleId.items()
                        if cid == int(channel_id)
                    ),
                    "Не указано",
                ),
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        await message.answer(
            text="Возникла непредвиденная ошибка. Обратитесь к администратору"
        )
        raise e

    log.debug(message.text)


@dp.callback_query(F.data.startswith("send:"))
async def send_post(callback):
    try:
        _, chan_id = callback.data.split(":")
        orig = sendPost_msg
        me = await bot.get_me()
        chan_id = int(chan_id)

        media = next(
            (
                (key, (value[-1] if isinstance(value, list) else value).file_id)
                for key in [
                    "photo",
                    "video",
                    "animation",
                    "audio",
                    "document",
                    "sticker",
                ]
                if (value := getattr(orig, key, None))
            ),
            None,
        )

        common_kwargs = {
            "chat_id": chan_id,
            **{
                key: getattr(orig, key)
                for key in [
                    "parse_mode",
                    "entities",
                    "link_preview_options",
                    "reply_parameters",
                    "reply_markup",
                    "disable_web_page_preview",
                    "disable_notification",
                    "protect_content",
                    "allow_sending_without_reply",
                ]
                if getattr(orig, key, None) is not None
            },
        }

        text = orig.text or orig.caption or ""

        try:
            admins = await bot.get_chat_administrators(chan_id)
            me_admin = next((a for a in admins if a.user.id == me.id), None)
            can_post = False
            if me_admin:
                if getattr(me_admin, "status", None) == "creator":
                    can_post = True
                elif getattr(me_admin, "status", None) == "administrator":
                    can_post = getattr(me_admin, "is_anonymous", None)
            if not can_post:
                log.warning(f"Бот не может публиковать анонимно в канале {chan_id}")
        except Exception as e:
            log.warning(f"Не удалось проверить админ-права:")
            log.debug(e)
            await callback.message.answer(
                "Возникла ошибка при проверке прав администратора. Убедитесь, что бот является администратором канала и имеет право публиковать сообщения анонимно."
            )

        if media:
            key, file_id = media
            method = {
                "photo": bot.send_photo,
                "video": bot.send_video,
                "animation": bot.send_animation,
                "audio": bot.send_audio,
                "document": bot.send_document,
                "sticker": bot.send_sticker,
            }[key]
            common_kwargs["caption"] = text
            sent = await method(**common_kwargs, **{key: file_id})
        else:
            sent = await bot.send_message(**common_kwargs, text=text)
            

        await bot.edit_message_reply_markup(
            chat_id=chan_id,
            message_id=sent.message_id,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="Откликнуться",
                            url=f"https://t.me/{me.username}?start={chan_id}_{sent.message_id}",
                        )
                    ]
                ]
            ),
        )

        title = next(
            (name for name, cid in channels_titleId.items() if cid == chan_id), None
        )
        await callback.message.edit_text(f"Опубликовано в {title}")

    except TelegramBadRequest as e:
        log.error(f"TelegramBadRequest при публикации: {e}")
        await callback.message.edit_text("Ошибка доступа к каналу.")
    except Exception as e:
        log.exception("Не удалось опубликовать пост")
        log.debug(e)
        await callback.message.edit_text(
            "Произошла ошибка при публикации. Обратитесь к администратору."
        )


@dp.message(F.from_user.id.in_(MODERATOR_IDS), F.chat.type == "private")
async def prompt_channel(message):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=name, callback_data=f"send:{cid}"
                )
            ]
            for name, cid in channels_titleId.items()
        ]
        + [[InlineKeyboardButton(text="Отмена", callback_data="cancel:send")]]
    )
    await message.answer(
        "<i>Выберите канал для публикации:</i>",
        parse_mode="HTML",
        reply_markup=keyboard,
    )

    global sendPost_msg
    sendPost_msg = message


@dp.callback_query(lambda c: c.data == "cancel:send")
async def cancel_send(callback):
    await callback.message.delete()
    global sendPost_msg
    sendPost_msg = None


@dp.startup()
async def on_startup():
    log.info("Бот запущен")


@dp.shutdown()
async def on_shutdown():
    log.info("Бот завершил работу")

@dp.message(~F.from_user.id.in_(MODERATOR_IDS), F.chat.type == "private")
async def notify_user(message):
    await message.answer(text='✅ Заявка успешно отправлена')


async def main():
    try:
        await get_channels()
        await dp.start_polling(bot)
    except TelegramUnauthorizedError:
        log.critical("Неверный токен")
    except Exception as e:
        log.exception("Критическая ошибка при запуске")
        log.debug(e)


asyncio.run(main())
