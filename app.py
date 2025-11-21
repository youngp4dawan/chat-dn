import discord
from discord.ext import commands
import subprocess
import time
import cv2
import numpy as np
from PIL import Image
import io
import asyncio
import os
import gc  # Garbage collector untuk memory management
import pytesseract  # OCR text recognition

# Konfigurasi
DEVICE_ID = "device_id_anda"  # Ganti dengan device ID ADB Anda
DISCORD_TOKEN = "discord_token_anda"  # Ganti dengan token bot Discord Anda

CHANNEL_ID = 123  # Ganti dengan Channel ID Anda

# File untuk menyimpan text
TEXT_FILE = "messages.txt"
REPLY_FILE = "reply.txt"

# Delay setelah text berhasil dikirim (dalam detik)
SEND_DELAY = 10

# Debug mode: Set True untuk menyimpan gambar grid dengan garis
DEBUG_MODE = False

# Inisialisasi Discord Bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Variabel global untuk kontrol
is_running = False
is_paused = False
loop_task = None
mode_chat = False  # Mode monitoring chat tanpa spam
loop_duration = 0  # Durasi loop dalam detik (0 = unlimited)
loop_start_time = 0  # Waktu mulai loop (timestamp)


class ADBController:
    def __init__(self, device_id):
        self.device_id = device_id
        self.screenshot_counter = 0  # Counter untuk cleanup berkala
    
    def tap(self, x, y):
        """Melakukan tap pada koordinat tertentu"""
        cmd = f"adb -s {self.device_id} shell input tap {x} {y}"
        subprocess.run(cmd, shell=True, capture_output=True)
    
    def input_text(self, text):
        """Mengirim text ke device"""
        # Escape special characters
        text = text.replace(" ", "%s")
        text = text.replace("'", "\\'")
        cmd = f"adb -s {self.device_id} shell input text \"{text}\""
        subprocess.run(cmd, shell=True, capture_output=True)
    
    def paste_text(self, text):
        """Mengirim text langsung ke emulator (tidak pakai clipboard)"""
        try:
            print(f"📝 Copy text: {text[:50]}...")
            
            # Ganti spasi dengan %s untuk ADB input text
            text_encoded = text.replace(' ', '%s')
            text_encoded = text_encoded.replace('\n', '')
            text_encoded = text_encoded.replace('\r', '')
            text_encoded = text_encoded.replace('\t', '')
            
            # Hapus karakter yang tidak didukung ADB
            # Hanya izinkan alphanumeric, %s (spasi), dan beberapa karakter dasar
            allowed_chars = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789%s.,!?-_()[]{}:;\'"@#&*+=/\\')
            text_encoded = ''.join(c for c in text_encoded if c in allowed_chars)
            
            # Kirim text langsung ke emulator
            cmd = f'adb -s {self.device_id} shell input text "{text_encoded}"'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"✅ Text berhasil di-paste ke input field")
                return True
            else:
                print(f"⚠️ Warning: {result.stderr if result.stderr else 'Unknown error'}")
                return False
            
        except Exception as e:
            print(f"❌ Error paste text: {e}")
            return False
    
    def key_event(self, keycode):
        """Mengirim key event"""
        cmd = f"adb -s {self.device_id} shell input keyevent {keycode}"
        subprocess.run(cmd, shell=True, capture_output=True)
    
    def take_screenshot(self):
        """Mengambil screenshot dari device dengan timeout dan cleanup"""
        try:
            # Ambil screenshot ke device dengan timeout
            subprocess.run(f"adb -s {self.device_id} shell screencap -p /sdcard/screenshot.png", 
                          shell=True, capture_output=True, timeout=10)
            
            # Pull screenshot ke komputer dengan timeout
            subprocess.run(f"adb -s {self.device_id} pull /sdcard/screenshot.png screenshot.png", 
                          shell=True, capture_output=True, timeout=10)
            
            # Baca screenshot
            img = cv2.imread("screenshot.png")
            
            # CLEANUP: Hapus screenshot di device setelah pull
            subprocess.run(f"adb -s {self.device_id} shell rm /sdcard/screenshot.png",
                          shell=True, capture_output=True, timeout=5)
            
            # CLEANUP: Increment counter dan hapus file lokal berkala
            self.screenshot_counter += 1
            if self.screenshot_counter >= 10:
                try:
                    if os.path.exists("screenshot.png"):
                        os.remove("screenshot.png")
                    self.screenshot_counter = 0
                except Exception as e:
                    print(f"⚠️ Cleanup warning: {e}")
            
            return img
            
        except subprocess.TimeoutExpired:
            print("⚠️ Screenshot timeout! ADB tidak merespon.")
            return None
        except Exception as e:
            print(f"⚠️ Error screenshot: {e}")
            return None
    
    def crop_screenshot(self, img, x1, y1, x2, y2):
        """Crop screenshot pada koordinat tertentu"""
        cropped = img[y1:y2, x1:x2]
        return cropped
    
    def check_color_at_coordinate(self, x, y, target_color, tolerance=10):
        """Cek apakah warna pada koordinat tertentu sesuai dengan target
        target_color: string hex color (contoh: '#d53b38')
        tolerance: toleransi perbedaan warna (0-255)
        """
        # Ambil screenshot
        screenshot = self.take_screenshot()
        
        if screenshot is None:
            return False
        
        # Pastikan koordinat dalam bounds
        h, w = screenshot.shape[:2]
        if x < 0 or x >= w or y < 0 or y >= h:
            print(f"⚠️ Koordinat ({x}, {y}) di luar bounds!")
            return False
        
        # Ambil warna pixel pada koordinat
        pixel_bgr = screenshot[y, x]  # OpenCV menggunakan BGR
        pixel_rgb = (int(pixel_bgr[2]), int(pixel_bgr[1]), int(pixel_bgr[0]))
        
        # Convert hex color ke RGB
        target_color = target_color.lstrip('#')
        target_rgb = tuple(int(target_color[i:i+2], 16) for i in (0, 2, 4))
        
        # Hitung perbedaan warna
        diff = sum(abs(pixel_rgb[i] - target_rgb[i]) for i in range(3))
        
        print(f"🎨 Warna di ({x}, {y}): RGB{pixel_rgb} | Target: RGB{target_rgb} | Diff: {diff}")
        
        # Cek apakah warna sesuai dengan toleransi
        if diff <= tolerance * 3:  # tolerance * 3 karena ada 3 channel RGB
            print(f"✅ Warna cocok!")
            return True
        else:
            print(f"❌ Warna tidak cocok")
            return False
    
    def ocr_text_from_screenshot(self, screenshot, x1, y1, x2, y2):
        """Melakukan OCR pada area tertentu dari screenshot
        Args:
            screenshot: Image dalam format BGR (OpenCV)
            x1, y1, x2, y2: Koordinat area untuk OCR
        Returns:
            str: Teks hasil OCR
        """
        try:
            # Crop area yang akan di-OCR
            cropped = screenshot[y1:y2, x1:x2]
            
            # Convert BGR ke RGB untuk PIL
            rgb_image = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_image)
            
            # Lakukan OCR
            text = pytesseract.image_to_string(pil_image, config='--psm 7').strip()
            
            return text
        except Exception as e:
            print(f"⚠️ Error OCR: {e}")
            return ""
    
    def cleanup_screenshots(self):
        """Bersihkan semua file screenshot temporary"""
        files_to_clean = [
            "screenshot.png",
            "cropped_message.png",
            "sent_message.png",
            "chat_monitor.jpg",
            "click_screenshot.jpg",
            "status_screenshot.png"
        ]
        
        cleaned_count = 0
        for file in files_to_clean:
            try:
                if os.path.exists(file):
                    os.remove(file)
                    cleaned_count += 1
            except Exception as e:
                print(f"⚠️ Tidak dapat hapus {file}: {e}")
        
        if cleaned_count > 0:
            print(f"🧹 {cleaned_count} file temporary dihapus")
        
        return cleaned_count


# Inisialisasi ADB Controller
adb = ADBController(DEVICE_ID)


def read_messages_from_file():
    """Membaca pesan dari file"""
    if os.path.exists(TEXT_FILE):
        with open(TEXT_FILE, "r", encoding="utf-8") as f:
            messages = [line.strip() for line in f.readlines() if line.strip()]
            return messages
    return []


def save_reply_to_file(text):
    """Menyimpan balasan ke file"""
    with open(REPLY_FILE, "w", encoding="utf-8") as f:
        f.write(text)


def read_reply_from_file():
    """Membaca balasan dari file"""
    if os.path.exists(REPLY_FILE):
        with open(REPLY_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


async def main_loop():
    """Loop utama program"""
    global is_running, is_paused, mode_chat, loop_duration, loop_start_time
    
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        print(f"Channel dengan ID {CHANNEL_ID} tidak ditemukan!")
        return
    
    messages = read_messages_from_file()
    message_index = 0
    loop_iteration = 0  # Counter iterasi loop
    cleanup_counter = 0  # Counter untuk cleanup berkala
    
    # Set waktu mulai
    if loop_duration > 0:
        loop_start_time = time.time()
    
    print("Bot dimulai...")
    if loop_duration > 0:
        print(f"⏱️ Mode: Loop terbatas selama {loop_duration} detik")
    else:
        print("📊 Mode: Loop unlimited")
    
    while is_running:
        try:
            # CLEANUP BERKALA: Setiap 50 iterasi untuk mencegah memory leak
            cleanup_counter += 1
            if cleanup_counter >= 50:
                print("🧹 Cleanup otomatis: Membersihkan file temporary...")
                adb.cleanup_screenshots()
                gc.collect()  # Force garbage collection
                cleanup_counter = 0
            
            # Cek jika sedang pause (menunggu balasan dari user)
            if is_paused:
                # Cek apakah user sudah mengirim reply
                if os.path.exists(REPLY_FILE):
                    reply_text = read_reply_from_file()
                    if reply_text:
                        print(f"📬 Reply diterima dari Discord: {reply_text[:50]}...")
                        
                        # Step 4a: Klik koordinat (279, 1036) untuk buka input field
                        print("Step 4a: Klik koordinat (279, 1036)")
                        adb.tap(279, 1036)
                        await asyncio.sleep(0.5)
                        
                        # Step 4b: Baca isi reply.txt
                        print(f"Step 4b: Copy isi reply.txt: {reply_text[:50]}...")
                        
                        # Step 4c: Paste isi reply.txt
                        print("Step 4c: Paste isi reply.txt")
                        adb.paste_text(reply_text)
                        await asyncio.sleep(0.5)
                        
                        # Step 4d: Klik tombol kirim (866, 1025)
                        print("Step 4d: Klik tombol kirim (866, 1025)")
                        adb.tap(866, 1025)
                        print(f"✅ Balasan berhasil dikirim: {reply_text[:50]}...")
                        
                        # Step 4e: Ambil dan kirim screenshot setelah reply (non-blocking)
                        async def send_screenshot_after_reply():
                            screenshot_file = None
                            try:
                                await asyncio.sleep(1)  # Tunggu sebentar agar reply terkirim
                                screenshot_after_reply = adb.take_screenshot()
                                
                                if screenshot_after_reply is not None:
                                    # Crop dengan koordinat yang sama (143, 6, 1016, 1073)
                                    cropped_after_reply = adb.crop_screenshot(screenshot_after_reply, 143, 6, 1016, 1073)
                                    
                                    # Simpan dengan nama unik untuk menghindari konflik
                                    screenshot_file = f"reply_{int(time.time())}.png"
                                    cv2.imwrite(screenshot_file, cropped_after_reply)
                                    
                                    # Kirim ke Discord dengan auto-delete setelah 10 detik
                                    with open(screenshot_file, "rb") as f:
                                        file = discord.File(f, filename="reply_sent.png")
                                        await channel.send("✅ Balasan terkirim! (delete 10s)", file=file, delete_after=10)
                                    print("✅ Screenshot balasan terkirim ke Discord (akan hilang otomatis)")
                                    
                                    # Cleanup memory
                                    del screenshot_after_reply, cropped_after_reply
                                else:
                                    print("⚠️ Gagal mengambil screenshot setelah reply")
                            except Exception as e:
                                print(f"⚠️ Error mengirim screenshot reply: {e}")
                            finally:
                                # CLEANUP: Hapus file setelah kirim
                                if screenshot_file and os.path.exists(screenshot_file):
                                    await asyncio.sleep(11)  # Tunggu Discord selesai upload
                                    try:
                                        os.remove(screenshot_file)
                                    except:
                                        pass
                                gc.collect()
                        
                        # Jalankan screenshot di background (non-blocking)
                        print("Step 4e: Mengambil screenshot di background...")
                        asyncio.create_task(send_screenshot_after_reply())

                        # Kosongkan isi reply.txt (jangan hapus file-nya)
                        with open(REPLY_FILE, "w", encoding="utf-8") as f:
                            f.write("")
                        print("🗑️ Isi reply.txt dikosongkan")
                        
                        # Update index pesan (lanjut ke pesan berikutnya di messages.txt)
                        message_index = (message_index + 1) % len(messages)
                        
                        # Resume program
                        is_paused = False
                        print("▶️ Program dilanjutkan! Loop berikutnya akan pakai messages.txt")
                        await asyncio.sleep(2)
                        continue
                
                await asyncio.sleep(1)
                continue
            
            # Reload messages jika ada perubahan
            messages = read_messages_from_file()
            if not messages:
                print("⚠️ File messages.txt kosong! Menunggu...")
                await asyncio.sleep(5)
                continue
            
            # Cek apakah sudah mencapai batas waktu
            if loop_duration > 0:
                elapsed_time = time.time() - loop_start_time
                if elapsed_time >= loop_duration:
                    print(f"\n" + "="*50)
                    print(f"⏱️ Waktu loop habis: {int(elapsed_time)} detik (target: {loop_duration} detik)")
                    print(f"✅ Menyelesaikan loop ke-{loop_iteration}, lanjut ke pengecekan warna...")
                    print("="*50 + "\n")
                    # Reset loop duration agar lanjut ke mode normal (cek warna)
                    loop_duration = 0
            
            # Jika mode chat aktif, skip proses spam dan langsung monitoring
            if mode_chat:
                # Cek apakah user mengirim reply (bahkan saat mode chat)
                if os.path.exists(REPLY_FILE):
                    reply_text = read_reply_from_file()
                    if reply_text:
                        print(f"📬 Reply diterima dari Discord (mode chat): {reply_text[:50]}...")
                        
                        # Keluar dari mode chat sementara untuk proses reply
                        mode_chat = False
                        
                        # Klik koordinat (279, 1036) untuk buka input field
                        print("Step: Klik koordinat (279, 1036)")
                        adb.tap(279, 1036)
                        await asyncio.sleep(0.5)
                        
                        # Paste isi reply.txt
                        print("Step: Paste isi reply.txt")
                        adb.paste_text(reply_text)
                        await asyncio.sleep(0.5)
                        
                        # Klik tombol kirim (866, 1025)
                        print("Step: Klik tombol kirim (866, 1025)")
                        adb.tap(866, 1025)
                        print(f"✅ Balasan berhasil dikirim: {reply_text[:50]}...")
                        
                        # Kosongkan isi reply.txt
                        with open(REPLY_FILE, "w", encoding="utf-8") as f:
                            f.write("")
                        print("🗑️ Isi reply.txt dikosongkan")
                        
                        # Kembali ke mode chat
                        mode_chat = True
                        print("📱 Kembali ke mode monitoring chat...")
                        await asyncio.sleep(2)
                        continue
                
                print("📱 Mode Chat: Monitoring tanpa spam...")
                
                # Proses screenshot di background (non-blocking)
                async def capture_and_send_monitor():
                    monitor_file = None
                    try:
                        screenshot = adb.take_screenshot()
                        if screenshot is not None:
                            cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                            
                            # Kompres gambar untuk size lebih kecil
                            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]  # Quality 60%
                            _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                            
                            # Simpan dengan nama unik
                            monitor_file = f"monitor_{int(time.time())}.jpg"
                            with open(monitor_file, "wb") as f:
                                f.write(buffer)
                            
                            # Kirim ke Discord dengan auto-delete 5 detik
                            with open(monitor_file, "rb") as f:
                                file = discord.File(f, filename="chat_monitor.jpg")
                                await channel.send("📱 Monitoring Chat", file=file, delete_after=5)
                            
                            # Cleanup memory
                            del screenshot, cropped, buffer
                    except Exception as e:
                        print(f"⚠️ Error monitoring: {e}")
                    finally:
                        # CLEANUP: Hapus file setelah kirim
                        if monitor_file and os.path.exists(monitor_file):
                            await asyncio.sleep(6)
                            try:
                                os.remove(monitor_file)
                            except:
                                pass
                        gc.collect()
                
                # Jalankan di background, langsung lanjut tanpa tunggu
                asyncio.create_task(capture_and_send_monitor())
                
                # Tunggu 10 detik sebelum screenshot berikutnya
                await asyncio.sleep(10)
                continue
            
            # Step 0: Klik pada koordinat (1577, 30)
            print("Step 0: Klik koordinat (1577, 30)")
            adb.tap(1577, 30)
            await asyncio.sleep(0.5)
            
            # Step 1: Klik pada koordinat (995, 993), jeda 0.5 detik
            print("Step 1: Klik koordinat (995, 993)")
            adb.tap(995, 993)
            await asyncio.sleep(0.5)
            
            # Step 2: Klik pada koordinat (279, 1036), jeda 0.5 detik
            print("Step 2: Klik koordinat (279, 1036)")
            adb.tap(279, 1036)
            await asyncio.sleep(0.5)
            
            # Step 3: Copy paste text dari file
            message = messages[message_index]
            print(f"Step 3: Copy & paste pesan dari file...")
            adb.paste_text(message)
            await asyncio.sleep(0.5)
            
            # Step 3b: Klik tombol kirim
            print(f"Step 3b: Klik tombol kirim (910, 1031)")
            adb.tap(910, 1031)
            print(f"✅ Pesan berhasil dikirim: {message[:50]}...")
            
            # Step 3b2: Ambil dan kirim screenshot setelah kirim pesan (non-blocking)
            async def send_screenshot_after_send():
                screenshot_file = None
                try:
                    await asyncio.sleep(1)  # Tunggu sebentar agar pesan terkirim
                    screenshot_after_send = adb.take_screenshot()
                    
                    if screenshot_after_send is not None:
                        # Crop dengan koordinat yang sama (143, 6, 1016, 1073)
                        cropped_after_send = adb.crop_screenshot(screenshot_after_send, 143, 6, 1016, 1073)
                        
                        # Simpan dengan nama unik untuk menghindari konflik
                        screenshot_file = f"sent_{int(time.time())}.png"
                        cv2.imwrite(screenshot_file, cropped_after_send)
                        
                        # Kirim ke Discord dengan auto-delete setelah 10 detik
                        with open(screenshot_file, "rb") as f:
                            file = discord.File(f, filename="sent_message.png")
                            await channel.send("✅ Pesan terkirim! (delete 10s)", file=file, delete_after=10)
                        print("✅ Screenshot terkirim ke Discord (akan hilang otomatis)")
                        
                        # Cleanup memory
                        del screenshot_after_send, cropped_after_send
                    else:
                        print("⚠️ Gagal mengambil screenshot setelah kirim")
                except Exception as e:
                    print(f"⚠️ Error mengirim screenshot: {e}")
                finally:
                    # CLEANUP: Hapus file setelah kirim
                    if screenshot_file and os.path.exists(screenshot_file):
                        await asyncio.sleep(11)  # Tunggu Discord selesai upload
                        try:
                            os.remove(screenshot_file)
                        except:
                            pass
                    gc.collect()
            
            # Jalankan screenshot di background (non-blocking)
            print("Step 3b2: Mengambil screenshot di background...")
            asyncio.create_task(send_screenshot_after_send())
            
            # Increment loop counter
            loop_iteration += 1
            
            # Delay setelah kirim (tunggu proses kirim selesai)
            print(f"⏱️ Menunggu {SEND_DELAY} detik...")
            for i in range(int(SEND_DELAY), 0, -1):
                print(f"⏱️ Countdown: {i} detik...", end='\r')
                await asyncio.sleep(1)
            remaining = SEND_DELAY - int(SEND_DELAY)
            if remaining > 0:
                await asyncio.sleep(remaining)
            print("\n✅ Delay selesai!")
            
            # Cek apakah masih dalam mode loop terbatas
            if loop_duration > 0:
                elapsed_time = time.time() - loop_start_time
                remaining_time = loop_duration - elapsed_time
                
                if elapsed_time < loop_duration:
                    print(f"🔄 Loop ke-{loop_iteration} selesai | Waktu berjalan: {int(elapsed_time)}s/{loop_duration}s | Skip pengecekan warna")
                    # Update index dan lanjut ke loop berikutnya
                    message_index = (message_index + 1) % len(messages)
                    await asyncio.sleep(2)
                    continue
                else:
                    print(f"⏰ Waktu loop habis! Loop ke-{loop_iteration} adalah loop terakhir")
                    print(f"➡️ Lanjut ke pengecekan warna...")
                    # Jangan reset loop_duration di sini, biarkan pengecekan warna berjalan
            
            # Step 3c: Deteksi warna merah di koordinat (100, 169)
            print("Step 3c: Mengecek warna di (100, 169)")
            if adb.check_color_at_coordinate(100, 169, '#d53b38', tolerance=15):
                print("Step 3d: Warna merah terdeteksi!")
                
                # Step 3d1: Ambil screenshot untuk OCR
                print("Step 3d1: Mengambil screenshot untuk OCR...")
                screenshot_for_ocr = adb.take_screenshot()
                
                if screenshot_for_ocr is not None:
                    # Step 3d2: OCR text pada koordinat (84, 167, 115, 195)
                    print("Step 3d2: Melakukan OCR pada koordinat (84, 167, 115, 195)...")
                    ocr_result = adb.ocr_text_from_screenshot(screenshot_for_ocr, 84, 167, 115, 195)
                    print(f"📝 Hasil OCR: '{ocr_result}'")
                
                await asyncio.sleep(0.5)
                print("Step 3e: Klik koordinat (68, 204)")
                adb.tap(68, 204)
                await asyncio.sleep(1)
                
                # Step 3f: Ambil screenshot
                print("Step 3f: Mengambil screenshot...")
                screenshot = adb.take_screenshot()
                
                if screenshot is not None:
                    # Step 3f1: Verifikasi dengan check_grid_slots untuk cek notifikasi merah di grid
                    print("Step 3f1: Verifikasi notifikasi merah di grid...")
                    slot_results = check_grid_slots()
                    
                    # Cek apakah ada notifikasi merah di salah satu grid
                    has_notification_in_grid = False
                    if slot_results:
                        for slot_num, is_filled, coords, has_notification in slot_results:
                            if has_notification:
                                has_notification_in_grid = True
                                print(f"✅ Notifikasi merah dikonfirmasi di Grid {slot_num}")
                                break
                    
                    # Jika tidak ada notifikasi merah di grid, false alarm
                    if not has_notification_in_grid:
                        print("⚠️ False alarm: Tidak ada notifikasi merah di grid mana pun")
                        print("➡️ Melewati proses deteksi, lanjut ke loop berikutnya...")
                        # Update index dan continue ke awal loop
                        message_index = (message_index + 1) % len(messages)
                        await asyncio.sleep(2)
                        continue
                    
                    # Step 3g: Crop screenshot (hanya jika ada notifikasi di grid)
                    print("Step 3g: Crop screenshot (143, 6, 1016, 1073)")
                    cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                    
                    # Simpan cropped image
                    cv2.imwrite("cropped_message.png", cropped)
                    
                    # Step 3h: Kirim ke Discord (non-blocking)
                    async def send_detection_screenshot():
                        try:
                            with open("cropped_message.png", "rb") as f:
                                file = discord.File(f, filename="message.png")
                                detection_msg = """📨 **Pesan baru terdeteksi!**
━━━━━━━━━━━━━━━━━━━━━━
🔍 **Preview pesan:**
• `!click1-6` - Lihat isi pesan (1=paling atas)

💬 **Balas pesan:**
• `!click1-6` untuk pilih user, lalu `!reply [pesan]` untuk balas"""
                                await channel.send(detection_msg, file=file)
                            print("✅ Screenshot berhasil dikirim ke Discord!")
                        except Exception as e:
                            print(f"⚠️ Error mengirim screenshot deteksi: {e}")
                    
                    print("Step 3h: Mengirim screenshot ke Discord di background...")
                    asyncio.create_task(send_detection_screenshot())
                    
                    # Step 3i: Pause program dan tunggu user reply
                    print("\n" + "="*50)
                    print("⏸️ Program di-pause, menunggu user mengirim !reply...")
                    print("ℹ️ Gunakan !click1-6 untuk preview atau !reply1-6 untuk balas")
                    print("="*50 + "\n")
                    is_paused = True
                    
                    # Kosongkan isi reply.txt (siap terima reply baru)
                    with open(REPLY_FILE, "w", encoding="utf-8") as f:
                        f.write("")
                    print("📝 File reply.txt dikosongkan, siap terima balasan baru")
                    
                    # SKIP semua step berikutnya, langsung continue ke awal loop
                    await asyncio.sleep(0.5)
                    continue
                else:
                    print("❌ Gagal mengambil screenshot")
            else:
                print("Step 3d: Warna merah tidak terdeteksi, skip")
                # Update index jika tidak ada warna merah
                message_index = (message_index + 1) % len(messages)
            
            await asyncio.sleep(0.5)
            
            # Delay sebelum loop berikutnya
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Error dalam loop: {e}")
            await asyncio.sleep(5)
    
    # CLEANUP saat loop selesai
    print("🧹 Loop selesai, membersihkan semua file...")
    adb.cleanup_screenshots()
    gc.collect()
    print("✅ Cleanup selesai")


@bot.event
async def on_ready():
    print(f"Bot Discord telah login sebagai {bot.user}")
    print(f"Device ADB: {DEVICE_ID}")


@bot.command(name="start")
async def start_bot(ctx, duration: int = 0):
    """Memulai bot 
    Penggunaan: 
    - !start          -> Loop unlimited dengan pengecekan warna
    - !start 50       -> Loop selama 50 detik tanpa cek warna, lalu lanjut cek warna
    """
    global is_running, loop_task, loop_duration, loop_start_time
    
    if is_running:
        await ctx.send("⚠️ Bot sudah berjalan!")
        return
    
    # Validasi input
    if duration < 0:
        await ctx.send("❌ Durasi tidak boleh negatif!")
        return
    
    is_running = True
    loop_duration = duration
    loop_start_time = 0
    loop_task = bot.loop.create_task(main_loop())
    
    if duration > 0:
        minutes = duration // 60
        seconds = duration % 60
        await ctx.send(f"""✅ **Bot dimulai!**
📨 Mode: Loop terbatas
⏱️ Durasi: {duration} detik ({minutes} menit {seconds} detik)
📝 Loop akan terus berjalan dan skip pengecekan warna sampai waktu habis
💡 Setelah waktu habis, bot akan selesaikan loop terakhir lalu lanjut cek warna
📋 Gunakan `!status` untuk info lengkap""")
    else:
        await ctx.send("""✅ **Bot dimulai!**
📨 Mode: Spam pesan otomatis (unlimited)
💡 Gunakan `!modechat` untuk monitoring
📋 Gunakan `!status` untuk info lengkap""")


@bot.command(name="stop")
async def stop_bot(ctx):
    """Menghentikan bot"""
    global is_running, is_paused, loop_task, loop_duration, loop_start_time
    
    if not is_running:
        await ctx.send("⚠️ Bot tidak sedang berjalan!")
        return
    
    is_running = False
    is_paused = False
    loop_duration = 0
    loop_start_time = 0
    if loop_task:
        loop_task.cancel()
    await ctx.send("🛑 Bot dihentikan!")


@bot.command(name="pause")
async def pause_bot(ctx):
    """Pause bot"""
    global is_paused
    
    if not is_running:
        await ctx.send("⚠️ Bot tidak sedang berjalan!")
        return
    
    if is_paused:
        await ctx.send("⚠️ Bot sudah dalam status pause!")
        return
    
    is_paused = True
    await ctx.send("⏸️ Bot di-pause!")


@bot.command(name="resume")
async def resume_bot(ctx):
    """Resume bot dari pause"""
    global is_paused
    
    if not is_running:
        await ctx.send("⚠️ Bot tidak sedang berjalan!")
        return
    
    if not is_paused:
        await ctx.send("⚠️ Bot tidak dalam status pause!")
        return
    
    is_paused = False
    await ctx.send("▶️ Bot dilanjutkan!")


def is_slot_empty(cell_bgr):
    """
    Cek apakah slot kosong berdasarkan warna di tengah slot.
    
    Args:
        cell_bgr: Image slot dalam format BGR
        
    Returns:
        True jika slot kosong, False jika ada item
    """
    # Warna slot kosong
    EMPTY_COLOR_1 = np.array([20, 20, 20])   # #141414
    EMPTY_COLOR_2 = np.array([28, 28, 29])   # #1d1c1c
    COLOR_TOLERANCE = 5
    
    h, w = cell_bgr.shape[:2]
    
    # Ambil area tengah (25% dari ukuran slot)
    center_y1 = h // 4
    center_y2 = 3 * h // 4
    center_x1 = w // 4
    center_x2 = 3 * w // 4
    
    center_area = cell_bgr[center_y1:center_y2, center_x1:center_x2]
    
    # Hitung rata-rata warna di area tengah
    mean_color = center_area.mean(axis=(0, 1))  # [B, G, R]
    
    # Cek apakah warna mendekati EMPTY_COLOR_1 atau EMPTY_COLOR_2
    diff_color1 = np.abs(mean_color - EMPTY_COLOR_1).max()
    diff_color2 = np.abs(mean_color - EMPTY_COLOR_2).max()
    
    # Jika salah satu warna cocok, berarti slot kosong
    is_empty = (diff_color1 <= COLOR_TOLERANCE) or (diff_color2 <= COLOR_TOLERANCE)
    
    return is_empty


def check_grid_slots():
    """
    Mengecek slot-slot di grid inventory untuk menentukan slot mana yang terisi.
    Returns list of tuples: [(slot_number, is_filled, coordinates, has_red_notification), ...]
    """
    try:
        # Ambil screenshot
        screenshot = adb.take_screenshot()
        if screenshot is None:
            return []
        
        # Koordinat area inventory untuk crop
        INV_X1, INV_Y1, INV_X2, INV_Y2 = 143, 6, 1016, 1073
        inv_img = screenshot[INV_Y1:INV_Y2, INV_X1:INV_X2]
        
        h, w = inv_img.shape[:2]
        
        # Setup grid
        GRID = []
        start_x, start_y = 0, 78
        slot_w, slot_h = 150, 130
        gap_x, gap_y = 0, 5
        rows, cols = 6, 1
        
        for r in range(rows):
            for c in range(cols):
                x1 = start_x + c * (slot_w + gap_x)
                y1 = start_y + r * (slot_h + gap_y)
                x2 = x1 + slot_w
                y2 = y1 + slot_h
                
                if x2 > w or y2 > h:
                    continue
                
                GRID.append((x1, y1, x2, y2))
        
        # Cek setiap slot
        slot_results = []
        
        # Buat copy untuk debug visualization (jika debug mode aktif)
        if DEBUG_MODE:
            debug_img = inv_img.copy()
        
        # Target warna merah untuk notifikasi
        target_red_bgr = np.array([56, 59, 213])  # BGR untuk #d53b38
        red_tolerance = 30  # Lebih ketat
        
        for idx, (x1, y1, x2, y2) in enumerate(GRID, start=1):
            cell = inv_img[y1:y2, x1:x2]
            
            # Cek apakah slot kosong
            is_empty = is_slot_empty(cell)
            is_filled = not is_empty
            
            # Koordinat tengah slot dalam full screen (untuk klik)
            center_x = INV_X1 + (x1 + x2) // 2
            center_y = INV_Y1 + (y1 + y2) // 2
            
            # Deteksi warna merah di area kanan slot (hanya jika slot terisi)
            has_red_notification = False
            if is_filled:
                # Area kanan atas slot yang lebih spesifik (untuk bulatan notifikasi)
                # Bulatan notifikasi biasanya ada di pojok kanan atas avatar
                cell_h, cell_w = cell.shape[:2]
                
                # Area fokus: 30 pixel dari kanan, 40 pixel dari atas
                search_x1 = max(0, cell_w - 30)
                search_y1 = 0
                search_y2 = min(40, cell_h)
                
                notification_area = cell[search_y1:search_y2, search_x1:]
                
                # Cari pixel yang mendekati warna merah
                diff = np.abs(notification_area.astype(np.int16) - target_red_bgr)
                diff_sum = diff.sum(axis=2)  # Sum across BGR channels
                
                # Hitung jumlah pixel yang cocok
                matching_pixels = np.sum(diff_sum <= red_tolerance * 3)
                
                # Hitung densitas (konsentrasi) pixel merah
                area_size = notification_area.shape[0] * notification_area.shape[1]
                if area_size > 0:
                    density = matching_pixels / area_size
                else:
                    density = 0
                
                # Bulatan notifikasi harus punya:
                # 1. Minimal 50 pixel merah (untuk bulatan kecil)
                # 2. Densitas minimal 5% (konsentrasi tinggi di area kecil)
                if matching_pixels >= 100 and density >= 0.10:  # 10% densitas
                    has_red_notification = True
                    print(f"🔴 Grid {idx}: Notifikasi merah terdeteksi! ({matching_pixels} pixel, density: {density:.2%})")
                else:
                    print(f"⚪ Grid {idx}: Tidak ada notifikasi ({matching_pixels} pixel, density: {density:.2%})")
            
            slot_results.append((idx, is_filled, (center_x, center_y), has_red_notification))
            
            # Debug: Gambar kotak di setiap slot
            if DEBUG_MODE:
                # Warna: Hijau jika terisi, Merah jika kosong, Magenta jika ada notifikasi
                if has_red_notification:
                    color = (255, 0, 255)  # Magenta untuk slot dengan notifikasi
                elif is_filled:
                    color = (0, 255, 0)  # Hijau untuk slot terisi
                else:
                    color = (0, 0, 255)  # Merah untuk slot kosong
                
                cv2.rectangle(debug_img, (x1, y1), (x2, y2), color, 2)
                
                # Gambar kotak kuning pada area pencarian notifikasi merah (hanya jika slot terisi)
                if is_filled:
                    # Kotak kuning: width=25px, height=25px
                    # Posisi: 20px margin dari kanan, 10px margin dari atas
                    box_width = 25
                    box_height = 23
                    margin_right = 23
                    margin_top = 10
                    
                    # Hitung posisi kotak kuning
                    search_x2_abs = x2 - margin_right  # 20px dari kanan
                    search_x1_abs = search_x2_abs - box_width  # Width 30px
                    search_y1_abs = y1 + margin_top  # 10px dari atas
                    search_y2_abs = search_y1_abs + box_height  # Height 30px
                    
                    # Gambar kotak kuning tipis untuk area pencarian
                    cv2.rectangle(debug_img, (search_x1_abs, search_y1_abs), 
                                (search_x2_abs, search_y2_abs), (0, 255, 255), 2)  # Kuning (BGR)
                
                # Tambahkan nomor slot dan status notifikasi
                label = f"{idx}"
                if has_red_notification:
                    label += " [!]"
                cv2.putText(debug_img, label, (x1 + 5, y1 + 25),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        # Simpan debug image jika mode debug aktif
        if DEBUG_MODE:
            debug_filename = f"debug_grid_{int(time.time())}.png"
            cv2.imwrite(debug_filename, debug_img)
            print(f"🐛 Debug: Grid visualization disimpan ke {debug_filename}")
        
        return slot_results
        
    except Exception as e:
        print(f"❌ Error check_grid_slots: {e}")
        return []


async def click_grid_slot(slot_number):
    """
    Klik slot berdasarkan nomor grid (1-6).
    """
    try:
        slot_results = check_grid_slots()
        
        if not slot_results:
            return False
        
        # Cari slot dengan nomor yang diminta
        for slot_num, is_filled, (x, y), has_notification in slot_results:
            if slot_num == slot_number:
                if is_filled:
                    adb.tap(x, y)
                    await asyncio.sleep(0.5)
                    return True
                else:
                    return False
        
        return False
        
    except Exception as e:
        return False


@bot.command(name="reply")
async def reply_command(ctx, *, message: str):
    """Command untuk membalas pesan (otomatis resume program)
    Penggunaan: !reply [balasan]
    """
    # JANGAN ubah is_paused di sini!
    # Biarkan main_loop yang handle semua logic
    
    try:
        # Simpan pesan ke file reply.txt
        save_reply_to_file(message)
        
        # Kirim konfirmasi tanpa screenshot (screenshot akan dikirim setelah balasan terkirim)
        confirmation_msg = f"✅ Balasan tersimpan: `{message[:100]}...`\n⏳ Bot akan memproses dan mengirim balasan..." if len(message) > 100 else f"✅ Balasan tersimpan: `{message}`\n⏳ Bot akan memproses dan mengirim balasan..."
        
        await ctx.send(confirmation_msg)
        
    except Exception as e:
        await ctx.send(f"❌ Error menyimpan balasan: {e}")


@bot.command(name="click1")
async def click1_command(ctx):
    """Klik grid slot 1 dan kirim screenshot
    Penggunaan: !click1
    """
    try:
        # Klik slot 1 dari grid
        success = await click_grid_slot(1)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            # Ambil screenshot dan crop
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                
                # Kompres gambar
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                # Simpan compressed image
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                # Kirim ke Discord
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot1.jpg")
                    await ctx.send("✅ Pesan 1 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 1 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="click2")
async def click2_command(ctx):
    """Klik grid slot 2 dan kirim screenshot
    Penggunaan: !click2
    """
    try:
        success = await click_grid_slot(2)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot2.jpg")
                    await ctx.send("✅ Pesan 2 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 2 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="click3")
async def click3_command(ctx):
    """Klik grid slot 3 dan kirim screenshot
    Penggunaan: !click3
    """
    try:
        success = await click_grid_slot(3)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot3.jpg")
                    await ctx.send("✅ Pesan 3 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 3 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="click4")
async def click4_command(ctx):
    """Klik grid slot 4 dan kirim screenshot
    Penggunaan: !click4
    """
    try:
        success = await click_grid_slot(4)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot4.jpg")
                    await ctx.send("✅ Pesan 4 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 4 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="click5")
async def click5_command(ctx):
    """Klik grid slot 5 dan kirim screenshot
    Penggunaan: !click5
    """
    try:
        success = await click_grid_slot(5)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot5.jpg")
                    await ctx.send("✅ Pesan 5 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 5 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="click6")
async def click6_command(ctx):
    """Klik grid slot 6 dan kirim screenshot
    Penggunaan: !click6
    """
    try:
        success = await click_grid_slot(6)
        
        if success:
            await ctx.send("📸 Mengambil screenshot...")
            
            screenshot = adb.take_screenshot()
            if screenshot is not None:
                cropped = adb.crop_screenshot(screenshot, 143, 6, 1016, 1073)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 60]
                _, buffer = cv2.imencode('.jpg', cropped, encode_param)
                
                with open("click_screenshot.jpg", "wb") as f:
                    f.write(buffer)
                
                with open("click_screenshot.jpg", "rb") as f:
                    file = discord.File(f, filename="slot6.jpg")
                    await ctx.send("✅ Pesan 6 diklik!", file=file)
            else:
                await ctx.send("❌ Gagal mengambil screenshot")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 6 (kosong atau tidak ditemukan)")
        
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="status")
async def status_command(ctx):
    """Cek status bot"""
    if is_running:
        if is_paused:
            status = "⏸️ Pause"
        elif mode_chat:
            status = "📱 Mode Chat (Monitoring)"
        elif loop_duration > 0:
            elapsed = int(time.time() - loop_start_time)
            remaining = loop_duration - elapsed
            status = f"🔄 Loop Terbatas ({elapsed}s/{loop_duration}s | Sisa: {remaining}s)"
        else:
            status = "🟢 Berjalan (Mode Spam)"
    else:
        status = "🔴 Berhenti"
    
    # Baca pesan dari file
    messages = read_messages_from_file()
    
    # Format pesan saat ini
    if messages:
        current_messages = "\n".join([f"  • {msg}" for msg in messages])
    else:
        current_messages = "  (Kosong)"
    
    status_text = f"""
**📊 STATUS BOT**
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**Bot:** {status}

**Pesan saat ini:**
{current_messages}
• `!setpesan` untuk mengubah
  Contoh: `!setpesan JASGEN SDN 2-3 50K`

**Delay setiap pesan:** {SEND_DELAY} detik
• `!setdelay` untuk mengubah
  Contoh: `!setdelay 150` (satuan detik)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
**📋 DAFTAR COMMAND:**

• `!start` - Memulai bot 
• `!stop` - Menghentikan bot (!start untuk mulai lagi)
• `!pause` - Pause bot sementara 
• `!resume` - Lanjutkan bot dari pause
• `!modechat` - Mode monitoring tanpa spam
• `!modespam` - Kembali ke mode spam pesan
• `!reply [pesan]` - Balas pesan
• `!click1-6` - Klik pesan sesuai dengan urutan & mengirimkan screenshot pesan
• `!hapus1-6` - Klik pesan sesuai dengan urutan & hapus pesan
• `!setpesan [pesan]` - Ubah pesan spam cth: `!setpesan Jasgen SDN 2-3 50K`
• `!lihatpesan` - Lihat pesan spam saat ini
• `!setdelay [detik]` - Ubah delay antar spam
• `!status` - Cek status bot
• `!cleanup` - Bersihkan file temporary (untuk optimasi memory)
• `!purge` - Hapus semua chat di channel
• `!hapuschat` - Hapus chat yang saat ini dipilih di emulator
• `!bantuan` - Bantuan lengkap
    """
    
    # Ambil screenshot
    try:
        print("📸 Mengambil screenshot untuk status...")
        screenshot = adb.take_screenshot()
        
        if screenshot is not None:
            # Simpan screenshot
            cv2.imwrite("status_screenshot.png", screenshot)
            
            # Kirim status text dan screenshot
            with open("status_screenshot.png", "rb") as f:
                file = discord.File(f, filename="screenshot.png")
                await ctx.send(status_text, file=file)
            print("✅ Status dan screenshot berhasil dikirim")
        else:
            # Jika screenshot gagal, kirim text saja
            await ctx.send(status_text)
            await ctx.send("⚠️ Gagal mengambil screenshot")
    except Exception as e:
        # Fallback jika error
        await ctx.send(status_text)
        await ctx.send(f"⚠️ Error mengambil screenshot: {e}")


@bot.command(name="setpesan")
async def set_message(ctx, *, message: str):
    """Mengubah isi messages.txt
    Penggunaan: !setpesan [pesan baru]
    Gunakan | untuk memisahkan beberapa pesan
    Contoh: !setpesan Halo|Selamat pagi|Terima kasih
    """
    try:
        # Split pesan jika ada separator |
        if '|' in message:
            messages = [msg.strip() for msg in message.split('|') if msg.strip()]
        else:
            messages = [message.strip()]
        
        # Kosongkan dan tulis ulang messages.txt
        with open(TEXT_FILE, "w", encoding="utf-8") as f:
            for msg in messages:
                f.write(f"{msg}\n")
        
        # Format pesan untuk ditampilkan
        message_list = "\n".join([f"  {i+1}. {msg}" for i, msg in enumerate(messages)])
        
        await ctx.send(f"""✅ **Pesan berhasil diupdate!**
📝 Total: {len(messages)} pesan

**Daftar Pesan:**
{message_list}
        """)
    
    except Exception as e:
        await ctx.send(f"❌ Error mengubah pesan: {e}")


@bot.command(name="lihatpesan")
async def view_messages(ctx):
    """Melihat isi messages.txt saat ini"""
    try:
        messages = read_messages_from_file()
        
        if not messages:
            await ctx.send("⚠️ File messages.txt kosong!")
            return
        
        message_list = "\n".join([f"  {i+1}. {msg}" for i, msg in enumerate(messages)])
        
        await ctx.send(f"""📋 **Daftar Pesan Saat Ini:**
Total: {len(messages)} pesan

{message_list}
        """)
    
    except Exception as e:
        await ctx.send(f"❌ Error membaca pesan: {e}")


@bot.command(name="setdelay")
async def set_delay(ctx, delay: float):
    """Mengubah delay setelah text dikirim
    Penggunaan: !setdelay [detik]
    Contoh: !setdelay 1.5
    """
    global SEND_DELAY
    
    try:
        if delay < 0:
            await ctx.send("❌ Delay tidak boleh negatif!")
            return
        
        SEND_DELAY = delay
        await ctx.send(f"✅ Delay berhasil diubah menjadi **{SEND_DELAY} detik**")
    
    except Exception as e:
        await ctx.send(f"❌ Error mengubah delay: {e}")


@bot.command(name="purge")
async def purge_command(ctx):
    """Menghapus semua pesan di channel ini"""
    try:
        deleted = await ctx.channel.purge(limit=None)
        await ctx.send(f"🗑️ Berhasil menghapus {len(deleted)} pesan!", delete_after=5)
    except Exception as e:
        await ctx.send(f"❌ Error menghapus pesan: {e}")


@bot.command(name="hapuschat")
async def hapus_chat(ctx):
    """Menghapus chat di emulator dengan klik otomatis"""
    try:
        await ctx.send("🗑️ Menghapus chat di emulator...")
        
        # Klik koordinat pertama (952, 43)
        print("Step 1: Klik koordinat (952, 43)")
        adb.tap(952, 43)
        await asyncio.sleep(0.5)
        
        # Klik koordinat kedua (914, 214)
        print("Step 2: Klik koordinat (914, 214)")
        adb.tap(914, 214)
        await asyncio.sleep(0.5)
        
        # Klik koordinat ketiga (1168, 753)
        print("Step 3: Klik koordinat (1168, 753)")
        adb.tap(1168, 753)
        
        await ctx.send("✅ Chat berhasil dihapus!")
        print("✅ Proses hapus chat selesai")
    
    except Exception as e:
        await ctx.send(f"❌ Error menghapus chat: {e}")
        print(f"❌ Error: {e}")


@bot.command(name="hapus1")
async def hapus1_command(ctx):
    """Klik grid slot 1 lalu hapus chat
    Penggunaan: !hapus1
    """
    try:
        # Klik slot 1 dari grid
        success = await click_grid_slot(1)
        
        if success:
            await ctx.send("🗑️ Pesan 1 diklik, menghapus chat...")
            
            # Proses hapus chat
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 1 (kosong atau tidak ditemukan)")
    
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="hapus2")
async def hapus2_command(ctx):
    """Klik grid slot 2 lalu hapus chat
    Penggunaan: !hapus2
    """
    try:
        success = await click_grid_slot(2)
        
        if success:
            await ctx.send("🗑️ Pesan 2 diklik, menghapus chat...")
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 2")
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="hapus3")
async def hapus3_command(ctx):
    """Klik grid slot 3 lalu hapus chat
    Penggunaan: !hapus3
    """
    try:
        success = await click_grid_slot(3)
        
        if success:
            await ctx.send("🗑️ Pesan 3 diklik, menghapus chat...")
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 3")
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="hapus4")
async def hapus4_command(ctx):
    """Klik grid slot 4 lalu hapus chat
    Penggunaan: !hapus4
    """
    try:
        success = await click_grid_slot(4)
        
        if success:
            await ctx.send("🗑️ Pesan 4 diklik, menghapus chat...")
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 4")
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="hapus5")
async def hapus5_command(ctx):
    """Klik grid slot 5 lalu hapus chat
    Penggunaan: !hapus5
    """
    try:
        success = await click_grid_slot(5)
        
        if success:
            await ctx.send("🗑️ Pesan 5 diklik, menghapus chat...")
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 5")
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="hapus6")
async def hapus6_command(ctx):
    """Klik grid slot 6 lalu hapus chat
    Penggunaan: !hapus6
    """
    try:
        success = await click_grid_slot(6)
        
        if success:
            await ctx.send("🗑️ Pesan 6 diklik, menghapus chat...")
            adb.tap(952, 43)
            await asyncio.sleep(0.5)
            adb.tap(914, 214)
            await asyncio.sleep(0.5)
            adb.tap(1168, 753)
            await ctx.send("✅ Chat berhasil dihapus!")
        else:
            await ctx.send("❌ Gagal mengklik Pesan 6")
    except Exception as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command(name="modechat")
async def mode_chat_command(ctx):
    """Aktifkan mode monitoring chat tanpa spam"""
    global mode_chat, is_paused, is_running, loop_task, loop_duration, loop_start_time
    
    if not is_running:
        await ctx.send("⚠️ Bot harus berjalan terlebih dahulu! Gunakan `!start`")
        return
    
    if mode_chat:
        await ctx.send("⚠️ Mode chat sudah aktif!")
        return
    
    await ctx.send("📱 Mode Chat diaktifkan! Menghentikan proses spam dan melakukan persiapan...")
    
    # Reset state dan restart loop
    mode_chat = False
    is_paused = False
    loop_duration = 0
    loop_start_time = 0
    
    # Cancel loop yang sedang berjalan
    if loop_task:
        loop_task.cancel()
        await asyncio.sleep(0.5)
    
    # Persiapan: klik koordinat untuk buka chat (HANYA SEKALI)
    print("Persiapan mode chat: klik (1577, 30)")
    adb.tap(1577, 30)
    await asyncio.sleep(0.7)
    
    print("Persiapan mode chat: klik (995, 993)")
    adb.tap(995, 993)
    await asyncio.sleep(0.7)
    
    print("Persiapan mode chat: klik (67, 211)")
    adb.tap(67, 211)
    await asyncio.sleep(0.7)
    
    # Aktifkan mode chat dan restart loop
    mode_chat = True
    loop_task = bot.loop.create_task(main_loop())
    
    await ctx.send("""✅ **Mode Chat aktif!**
📸 Monitoring screenshot setiap 10 detik
💬 Gunakan `!click1-6` untuk pilih user, lalu `!reply [pesan]` untuk balas
🔄 Screenshot otomatis hilang setelah 5 detik""")
    print("📱 Mode Chat: Aktif - Loop direstart")


@bot.command(name="modespam")
async def mode_spam_command(ctx):
    """Kembali ke mode normal (spam pesan)"""
    global mode_chat, is_paused, is_running, loop_task, loop_duration, loop_start_time
    
    if not is_running:
        await ctx.send("⚠️ Bot harus berjalan terlebih dahulu!")
        return
    
    if not mode_chat:
        await ctx.send("⚠️ Mode spam sudah aktif!")
        return
    
    # Reset semua state
    mode_chat = False
    is_paused = False
    loop_duration = 0
    loop_start_time = 0
    
    # Restart loop agar kembali ke flow normal
    if loop_task:
        loop_task.cancel()
    
    loop_task = bot.loop.create_task(main_loop())
    
    await ctx.send("📨 Mode Spam diaktifkan! Bot restart dan akan mengirim pesan otomatis dari awal.")
    print("📨 Mode Spam: Aktif - Loop direstart")


@bot.command(name="cleanup")
async def cleanup_command(ctx):
    """Membersihkan file temporary secara manual"""
    try:
        await ctx.send("🧹 Membersihkan file temporary...")
        count = adb.cleanup_screenshots()
        gc.collect()
        await ctx.send(f"✅ Cleanup selesai! {count} file dihapus, memory dibersihkan.")
    except Exception as e:
        await ctx.send(f"❌ Error cleanup: {e}")


@bot.command(name="bantuan")
async def help_command(ctx):
    """Menampilkan bantuan"""
    help_text = """
**🤖 Daftar Command Bot**
━━━━━━━━━━━━━━━━━━━━━━
`!start [detik]` - Memulai bot
  • `!start` - Loop unlimited dengan cek warna
  • `!start 50` - Loop selama 50 detik tanpa cek warna
`!stop` - Menghentikan bot
`!pause` - Pause bot
`!resume` - Lanjutkan bot dari pause
`!modechat` - Mode monitoring tanpa spam
`!modespam` - Kembali ke mode spam pesan
`!reply [balasan]` - Balas pesan saat pause (otomatis)
`!click1-6` - Klik pesan & lihat screenshot
`!hapus1-6` - Klik pesan & hapus chat
`!setpesan [pesan]` - Ubah isi messages.txt (pisah dengan |)
`!lihatpesan` - Lihat isi messages.txt
`!setdelay [detik]` - Ubah delay setelah kirim pesan
`!status` - Cek status bot
`!cleanup` - Bersihkan file temporary (optimasi memory)
`!purge` - Hapus semua chat di channel
`!hapuschat` - Hapus chat di emulator
`!bantuan` - Menampilkan bantuan ini

**Contoh:**
`!reply Terima kasih atas pesannya!`
`!click3` - Lihat isi pesan 3
`!hapus4` - Hapus chat pesan 4
`!setpesan Halo|Selamat pagi|Terima kasih`
`!setdelay 30`
    """
    await ctx.send(help_text)


def check_adb_connection():
    """Cek apakah ADB sudah terkoneksi dengan device"""
    try:
        # Cek daftar device yang terkoneksi
        result = subprocess.run(
            f"adb devices",
            shell=True,
            capture_output=True,
            text=True,
            timeout=5
        )
        
        # Parse output untuk cari device ID
        output = result.stdout
        lines = output.strip().split('\n')
        
        # Cek apakah device_id ada di daftar
        for line in lines[1:]:  # Skip header "List of devices attached"
            if DEVICE_ID in line and 'device' in line:
                return True
        
        return False
        
    except Exception as e:
        print(f"❌ Error checking ADB connection: {e}")
        return False


if __name__ == "__main__":
    print("="*50)
    print("🤖 Discord ADB Bot")
    print("="*50)
    print(f"Device ID: {DEVICE_ID}")
    print(f"Text File: {TEXT_FILE}")
    print("="*50)
    
    # Cek koneksi ADB sebelum memulai
    print("🔍 Memeriksa koneksi ADB...")
    if not check_adb_connection():
        print("\n" + "="*50)
        print("❌ ERROR: ADB tidak terkoneksi!")
        print(f"⚠️  Device '{DEVICE_ID}' tidak ditemukan")
        print("="*50)
        print("\n📋 Solusi:")
        print("1. Pastikan emulator sudah berjalan")
        print("2. Jalankan command: adb devices")
        print("3. Pastikan device muncul di list")
        print("4. Jika perlu, restart adb: adb kill-server && adb start-server")
        print("="*50)
        input("\nTekan Enter untuk keluar...")
        exit(1)
    
    print("✅ ADB terkoneksi dengan device!")
    
    # Pastikan file messages.txt ada
    if not os.path.exists(TEXT_FILE):
        with open(TEXT_FILE, "w", encoding="utf-8") as f:
            f.write("Pesan default 1\n")
            f.write("Pesan default 2\n")
            f.write("Pesan default 3\n")
        print(f"✅ File {TEXT_FILE} telah dibuat dengan pesan default")
    
    # Pastikan file reply.txt ada (kosong)
    if not os.path.exists(REPLY_FILE):
        with open(REPLY_FILE, "w", encoding="utf-8") as f:
            f.write("")
        print(f"✅ File {REPLY_FILE} telah dibuat (kosong)")
    
    print("🚀 Memulai Discord Bot...")
    print("="*50 + "\n")
    
    # Jalankan bot
    try:
        bot.run(DISCORD_TOKEN)
    except KeyboardInterrupt:
        print("\n\n🛑 Bot dihentikan oleh user")
    except Exception as e:
        print(f"\n\n❌ Error menjalankan bot: {e}")
