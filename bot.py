import os
import asyncio
import datetime
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, Defaults

user_approvals = {}

GUNLER = {
    'pazar': 0,
    'pazartesi': 1, 
    'sali': 2, 
    'çarşamba': 3, 'carsamba': 3,
    'perşembe': 4, 'persembe': 4, 
    'cuma': 5,
    'cumartesi': 6
}

TR_TZ = datetime.timezone(datetime.timedelta(hours=3))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mesaj = (
        "Randevu ve İdman asistanın hazır!\n\n"
        "📅 **Hatırlatıcı Kurmak İçin:** `/kur cuma 14:30`\n"
        "🏋️‍♂️ **İdman Hatırlatıcısı İçin:** `/spor persembe 18:00`\n"
        "📋 **Aktif Alarmlarını Görmek İçin:** `/listele`\n"
        "❌ **Alarm İptal Etmek İçin:** `/iptal kur cuma 14:30`\n"
        "🕒 **Botun Saatini Görmek İçin:** `/saat`"
    )
    await update.message.reply_text(mesaj, parse_mode='Markdown')


async def saat_kontrol(update: Update, context: ContextTypes.DEFAULT_TYPE):
    su_an = datetime.datetime.now(TR_TZ)
    await update.message.reply_text(f"🤖 Botun şu anki Türkiye saati: {su_an.strftime('%Y-%m-%d %H:%M:%S')}")


# ==========================================
# LİSTELE VE İPTAL BLOKLARI
# ==========================================

async def listele(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    mevcut_gorevler = context.job_queue.jobs()
    kullanici_gorevleri = [job for job in mevcut_gorevler if job.name and str(chat_id) in job.name]

    if not kullanici_gorevleri:
        await update.message.reply_text("📭 Şu an kurulu hiçbir hatırlatıcın yok.")
        return

    mesaj = "📋 **Aktif Hatırlatıcıların:**\n\n"
    for i, job in enumerate(kullanici_gorevleri, 1):
        parcalar = job.name.split('_')
        tur = parcalar[0] 
        gun = parcalar[2]
        saat = parcalar[3]
        
        if tur == "spor":
            mesaj += f"{i}. 🏋️‍♂️ İdman: {gun.capitalize()} {saat} (İptal kodu: `/iptal spor {gun} {saat}`)\n"
        else:
            mesaj += f"{i}. 📅 Randevu: {gun.capitalize()} {saat} (İptal kodu: `/iptal kur {gun} {saat}`)\n"
            
    await update.message.reply_text(mesaj, parse_mode='Markdown')


async def iptal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Belirtilen hatırlatıcıyı JobQueue'dan siler."""
    chat_id = update.effective_chat.id
    
    try:
        # Mesajı parçala: ['/iptal', 'kur', 'cuma', '14:30']
        _, tur, gun_str, saat_str = update.message.text.lower().split()
        
        if tur not in ['kur', 'spor']:
            raise ValueError
            
        # Silinecek görevin tam adını tekrar inşa ediyoruz
        gorev_adi = f"{tur}_{chat_id}_{gun_str}_{saat_str}"
        
        # Bu isme sahip görevleri bul
        bulunan_gorevler = context.job_queue.get_jobs_by_name(gorev_adi)
        
        if not bulunan_gorevler:
            await update.message.reply_text("❌ Böyle bir hatırlatıcı bulunamadı. `/listele` yazarak tam adına bakabilirsin.", parse_mode='Markdown')
            return
            
        # Görevleri kuyruktan sil (iptal et)
        for job in bulunan_gorevler:
            job.schedule_removal()
            
        await update.message.reply_text(f"✅ {gun_str.capitalize()} {saat_str} için olan {tur} hatırlatıcısı başarıyla iptal edildi!")
        
    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Lütfen listedeki gibi tam yazın:\nÖrnek: `/iptal kur cuma 14:30`", parse_mode='Markdown')


# ==========================================
# NORMAL HATIRLATICI BLOKLARI (/kur)
# ==========================================

async def send_reminders_loop(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    user_approvals[chat_id] = False 
    
    while not user_approvals.get(chat_id, False):
        keyboard = [[InlineKeyboardButton("Tamam, onaylıyorum 👍", callback_data='approved')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id=chat_id, 
            text="🔔 Randevu zamanı! Lütfen bildirim onayını ver.", 
            reply_markup=reply_markup
        )
        await asyncio.sleep(600)

async def scheduled_task(context: ContextTypes.DEFAULT_TYPE):
    chat_id = context.job.chat_id
    await context.bot.send_message(chat_id=chat_id, text="Zamanlayıcı tetiklendi! Bildirim döngüsü başlıyor...")
    asyncio.create_task(send_reminders_loop(chat_id, context))

async def kur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    try:
        _, gun_str, saat_str = update.message.text.lower().split()
        
        gun_no = GUNLER.get(gun_str)
        if gun_no is None:
            await update.message.reply_text("Geçersiz gün! Lütfen 'pazartesi', 'cuma' gibi bir gün yazın.")
            return

        saat, dakika = map(int, saat_str.split(':'))
        zaman = datetime.time(hour=saat, minute=dakika)

        job = context.job_queue.run_daily(
            scheduled_task,
            time=zaman,
            days=(gun_no,),
            chat_id=chat_id,
            name=f"kur_{chat_id}_{gun_str}_{saat_str}"
        )

        if job and job.next_t:
            sonraki = job.next_t.strftime('%Y-%m-%d %H:%M:%S')
            await update.message.reply_text(
                f"✅ Başarılı! Her hafta {gun_str.capitalize()} günü saat {saat_str}'da sana hatırlatıcı döngüsü göndereceğim.\n"
                f"🕒 **Sistemin hesapladığı İLK tetiklenme tarihi:** {sonraki}"
            )
        else:
            await update.message.reply_text("✅ Başarılı! Ancak zaman hesaplanırken bir sorun oluştu.")

    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Lütfen şu şekilde yazın:\n`/kur cuma 14:30`", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"Bir hata oluştu: {str(e)}")


# ==========================================
# SPOR RANDEVU BLOKLARI (/spor)
# ==========================================

async def spor_dongusu(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    user_approvals[chat_id] = False 
    
    while not user_approvals.get(chat_id, False):
        keyboard = [[InlineKeyboardButton("✅ Randevumu Aldım!", callback_data='approved')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id=chat_id, 
            text="🚨 İdman randevunu alma vakti geldi! Tesis uygulamasından yerini ayırt ve onayla.", 
            reply_markup=reply_markup
        )
        await asyncio.sleep(600)

async def spor_hatirlatici_tetikle(context: ContextTypes.DEFAULT_TYPE):
    chat_id = context.job.chat_id
    await context.bot.send_message(chat_id=chat_id, text="Zamanlayıcı tetiklendi! Randevu alma döngüsü başlıyor...")
    asyncio.create_task(spor_dongusu(chat_id, context))

async def spor_randevu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    try:
        _, hedef_gun_str, saat_str = update.message.text.lower().split()
        
        hedef_gun_no = GUNLER.get(hedef_gun_str)
        if hedef_gun_no is None:
            await update.message.reply_text("Geçersiz gün girdin!")
            return

        saat, dakika = map(int, saat_str.split(':'))
        zaman = datetime.time(hour=saat, minute=dakika)

        hatirlatici_gun_no = (hedef_gun_no - 3) % 7
        hatirlatici_gun_adi = [k for k, v in GUNLER.items() if v == hatirlatici_gun_no][0]

        job = context.job_queue.run_daily(
            spor_hatirlatici_tetikle, 
            time=zaman,
            days=(hatirlatici_gun_no,), 
            chat_id=chat_id,
            name=f"spor_{chat_id}_{hedef_gun_str}_{saat_str}"
        )

        if job and job.next_t:
            sonraki = job.next_t.strftime('%Y-%m-%d %H:%M:%S')
            await update.message.reply_text(
                f"🏋️‍♂️ Başarılı! {hedef_gun_str.capitalize()} günkü idmanın için randevu sistemini {hatirlatici_gun_adi.capitalize()} günü saat {saat_str}'da sana hatırlatacağım.\n"
                f"🕒 **İlk alarm tarihi:** {sonraki}"
            )
        else:
            await update.message.reply_text("✅ Başarılı ama zaman hesaplanamadı.")

    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Şöyle yaz: `/spor persembe 18:00`", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"Bir hata oluştu: {str(e)}")


# ==========================================
# ORTAK BUTON İŞLEYİCİ
# ==========================================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = update.effective_chat.id
    await query.answer()

    if query.data == 'approved':
        user_approvals[chat_id] = True  
        await query.edit_message_text(text="✅ Onay alındı! Bir sonraki göreve kadar seni rahatsız etmeyeceğim.")


# ==========================================
# RENDER İÇİN SAHTE WEB SUNUCUSU
# ==========================================
class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Render ping attığında 200 (Başarılı) kodu dönecek
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Render kandirildi! Bot 7/24 Ayakta.")

def run_dummy_server():
    # Render'ın atadığı PORT'u al, bulamazsa 8080 kullan
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), DummyHandler)
    server.serve_forever()


# ==========================================
# MAIN BAŞLATICI
# ==========================================

def main():
    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    
    if not TOKEN:
        raise ValueError("TELEGRAM_TOKEN bulunamadı! Lütfen ayarlarını kontrol et.")
    
    # Sahte web sunucusunu arka planda ayrı bir iş parçacığı (thread) olarak başlat
    threading.Thread(target=run_dummy_server, daemon=True).start()
    
    defaults = Defaults(tzinfo=TR_TZ)
    app = Application.builder().token(TOKEN).defaults(defaults).build()

    # Handler'ları ekliyoruz
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("saat", saat_kontrol)) 
    app.add_handler(CommandHandler("kur", kur))
    app.add_handler(CommandHandler("spor", spor_randevu))
    app.add_handler(CommandHandler("listele", listele)) 
    app.add_handler(CommandHandler("iptal", iptal)) 
    
    app.add_handler(CallbackQueryHandler(button_handler))

    print("Bot dinlemeye başladı...")
    app.run_polling()

if __name__ == '__main__':
    main()