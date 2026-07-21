import os
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, Defaults # type: ignore

from gorevler import TR_TZ,start,saat_kontrol,kur, spor_randevu , listele , iptal , button_handler


def main():
    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    
    if not TOKEN:
        raise ValueError("TELEGRAM_TOKEN bulunamadı! Lütfen ayarlarını kontrol et.")
    
    
    defaults = Defaults(tzinfo=TR_TZ)
    app = Application.builder().token(TOKEN).defaults(defaults).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("saat", saat_kontrol)) 
    app.add_handler(CommandHandler("kur", kur))
    app.add_handler(CommandHandler("spor", spor_randevu))
    app.add_handler(CommandHandler("listele", listele)) 
    app.add_handler(CommandHandler("iptal", iptal)) 
    
    app.add_handler(CallbackQueryHandler(button_handler))

    print("Bot başladı...")
    app.run_polling()

if __name__ == '__main__':
    main()