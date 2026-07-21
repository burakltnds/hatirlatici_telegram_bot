import os
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, Defaults, ContextTypes
from gorevler import TR_TZ, start, saat_kontrol, kur, spor_randevu, listele, iptal, button_handler, scheduled_task, spor_hatirlatici_tetikle, GUNLER
from veritabani import veritabani_kur, tum_hatirlaticilari_getir
import datetime

async def post_init(application: Application):
    veritabani_kur()
    kayitlar = tum_hatirlaticilari_getir()
    
    for chat_id, tur, gun_str, saat_str, job_name, tekrarli in kayitlar:
        gun_no = GUNLER.get(gun_str)
        if gun_no is None:
            continue
            
        saat, dakika = map(int, saat_str.split(':'))
        zaman = datetime.time(hour=saat, minute=dakika)
        
        hedef_fonk = scheduled_task if tur == "kur" else spor_hatirlatici_tetikle
        
        application.job_queue.run_daily(
            hedef_fonk,
            time=zaman,
            days=(gun_no,),
            chat_id=chat_id,
            name=job_name,
            data={"tekrarli": bool(tekrarli)}
        )
    print(f"🔄 Veritabanından {len(kayitlar)} aktif hatırlatıcı yüklendi.")

def main():
    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    if not TOKEN:
        raise ValueError("TELEGRAM_TOKEN bulunamadı!")
    
    defaults = Defaults(tzinfo=TR_TZ)
    app = Application.builder().token(TOKEN).defaults(defaults).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("saat", saat_kontrol)) 
    app.add_handler(CommandHandler("kur", kur))
    app.add_handler(CommandHandler("spor", spor_randevu))
    app.add_handler(CommandHandler("listele", listele)) 
    app.add_handler(CommandHandler("iptal", iptal)) 
    app.add_handler(CallbackQueryHandler(button_handler))

    print("Bot veritabanı destekli başladı...")
    app.run_polling()

if __name__ == '__main__':
    main()