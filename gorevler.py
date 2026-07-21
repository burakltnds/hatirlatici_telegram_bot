import asyncio
import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from veritabani import hatirlatici_kaydet, hatirlatici_sil, tekrar_guncelle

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
        
        tekrarli_mi = job.data.get("tekrarli", False) if job.data else False
        durum_ikonu = "🔄 Her Hafta" if tekrarli_mi else "⏱️ Tek Seferlik"
        
        if tur == "spor":
            mesaj += f"{i}. 🏋️‍♂️ İdman: {gun.capitalize()} {saat} | _{durum_ikonu}_ (İptal: `/iptal spor {gun} {saat}`)\n"
        else:
            mesaj += f"{i}. 📅 Randevu: {gun.capitalize()} {saat} | _{durum_ikonu}_ (İptal: `/iptal kur {gun} {saat}`)\n"
            
    await update.message.reply_text(mesaj, parse_mode='Markdown')

async def iptal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    try:
        _, tur, gun_str, saat_str = update.message.text.lower().split()
        
        if tur not in ['kur', 'spor']:
            raise ValueError

        gorev_adi = f"{tur}_{chat_id}_{gun_str}_{saat_str}"
        
        bulunan_gorevler = context.job_queue.get_jobs_by_name(gorev_adi)
        
        if not bulunan_gorevler:
            await update.message.reply_text("❌ Böyle bir hatırlatıcı bulunamadı. `/listele` yazarak tam adına bakabilirsin.", parse_mode='Markdown')
            return
            
        for job in bulunan_gorevler:
            job.schedule_removal()
            hatirlatici_sil(job.name)  # Veritabanından da siliyoruz
            
        await update.message.reply_text(f"✅ {gun_str.capitalize()} {saat_str} için olan {tur} hatırlatıcısı başarıyla iptal edildi!")
        
    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Lütfen listedeki gibi tam yazın:\nÖrnek: `/iptal kur cuma 14:30`", parse_mode='Markdown')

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
    job = context.job
    chat_id = job.chat_id
    await context.bot.send_message(chat_id=chat_id, text="Zamanlayıcı tetiklendi! Bildirim döngüsü başlıyor...")
    asyncio.create_task(send_reminders_loop(chat_id, context))
    
    if not job.data.get("tekrarli", False):
        job.schedule_removal()
        hatirlatici_sil(job.name)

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

        job_name = f"kur_{chat_id}_{gun_str}_{saat_str}_{datetime.datetime.now().timestamp()}"

        job = context.job_queue.run_daily(
            scheduled_task,
            time=zaman,
            days=(gun_no,),
            chat_id=chat_id,
            name=job_name,
            data={"tekrarli": False}
        )

        # Veritabanına kaydediyoruz
        hatirlatici_kaydet(chat_id, "kur", gun_str, saat_str, job_name, tekrarli=0)

        keyboard = [
            [
                InlineKeyboardButton("🔄 Evet, Her Hafta", callback_data=f"tekrar_evet_{job_name}"),
                InlineKeyboardButton("⏱️ Hayır, Tek Seferlik", callback_data=f"tekrar_hayir_{job_name}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ Zaman ayarlandı: {gun_str.capitalize()} günü saat {saat_str}.\n\n"
            f"Bu hatırlatıcının **her hafta tekrarlanmasını** istiyor musun?",
            reply_markup=reply_markup
        )

    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Lütfen şu şekilde yazın:\n`/kur cuma 14:30`", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"Bir hata oluştu: {str(e)}")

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
    job = context.job
    chat_id = job.chat_id
    await context.bot.send_message(chat_id=chat_id, text="Zamanlayıcı tetiklendi! Randevu alma döngüsü başlıyor...")
    asyncio.create_task(spor_dongusu(chat_id, context))
    
    if not job.data.get("tekrarli", False):
        job.schedule_removal()
        hatirlatici_sil(job.name)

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

        job_name = f"spor_{chat_id}_{hedef_gun_str}_{saat_str}_{datetime.datetime.now().timestamp()}"

        job = context.job_queue.run_daily(
            spor_hatirlatici_tetikle, 
            time=zaman,
            days=(hatirlatici_gun_no,), 
            chat_id=chat_id,
            name=job_name,
            data={"tekrarli": False}
        )

        # Veritabanına kaydediyoruz
        hatirlatici_kaydet(chat_id, "spor", hedef_gun_str, saat_str, job_name, tekrarli=0)

        keyboard = [
            [
                InlineKeyboardButton("🔄 Evet, Her Hafta", callback_data=f"spor_evet_{job_name}"),
                InlineKeyboardButton("⏱️ Hayır, Tek Seferlik", callback_data=f"spor_hayir_{job_name}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"🏋️‍♂️ Zaman ayarlandı: {hedef_gun_str.capitalize()} idmanı için {hatirlatici_gun_adi.capitalize()} günü saat {saat_str}.\n\n"
            f"Bu hatırlatıcının **her hafta tekrarlanmasını** istiyor musun?",
            reply_markup=reply_markup
        )

    except ValueError:
        await update.message.reply_text("❌ Hatalı format! Şöyle yaz: `/spor persembe 18:00`", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"Bir hata oluştu: {str(e)}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = update.effective_chat.id
    await query.answer()  
    
    data = query.data  
    
    if data == 'approved':
        user_approvals[chat_id] = True  
        await query.edit_message_text(
            text="✅ Onay alındı! Bir sonraki göreve kadar seni rahatsız etmeyeceğim.",
            reply_markup=None
        )
        
    elif "evet" in data:
        parcalar = data.split("_", 2)
        job_name = parcalar[2] if len(parcalar) > 2 else ""
        
        tekrar_guncelle(job_name, True)  # Veritabanında güncelle
        
        for job in context.job_queue.jobs():
            if job.name == job_name:
                job.data["tekrarli"] = True
                
        await query.edit_message_text(
            text="✅ Başarılı! Bu hatırlatıcı **her hafta** tekrarlanacak şekilde ayarlandı.",
            reply_markup=None
        )
        
    elif "hayir" in data:
        parcalar = data.split("_", 2)
        job_name = parcalar[2] if len(parcalar) > 2 else ""
        
        tekrar_guncelle(job_name, False)  # Veritabanında güncelle
        
        for job in context.job_queue.jobs():
            if job.name == job_name:
                job.data["tekrarli"] = False
                
        await query.edit_message_text(
            text="✅ Başarılı! Bu hatırlatıcı **sadece bir kez** çalıştırılacak.",
            reply_markup=None
        )