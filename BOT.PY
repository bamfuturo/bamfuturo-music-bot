import os
import subprocess
import time
import requests
import asyncio
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, error

# Su Token
TOKEN = '8392592923:AAEu06SwjWV0gBOrXahhZBkqVKhkeb5jfjQ'

def buscar_caratula_online(nombre_cancion):
    try:
        url = f"https://itunes.apple.com/search?term={nombre_cancion}&entity=song&limit=1"
        response = requests.get(url, timeout=10).json()
        if response['resultCount'] > 0:
            return response['results'][0]['artworkUrl100'].replace('100x100bb', '600x600bb')
    except:
        return None
    return None

async def animar_reloj_inifinito(mensaje_reloj, evento_finalizado):
    relojes = ["⏳", "⌛"]
    idx = 0
    while not evento_finalizado.is_set():
        try:
            await mensaje_reloj.edit_text(relojes[idx % 2])
            idx += 1
            await asyncio.sleep(1.2)
        except Exception:
            await asyncio.sleep(2)
            continue

async def convertir_a_mp3(update: Update, context: ContextTypes.DEFAULT_TYPE):
    archivo = update.message.audio or update.message.document
    if not archivo: return 

    mensaje_orden = await update.message.reply_text("ORDEN EN PROCESO... TRANSFORMANDO MUSICA")
    mensaje_reloj = await update.message.reply_text("⏳")
    
    evento_finalizado = asyncio.Event()
    tarea_animacion = asyncio.create_task(animar_reloj_inifinito(mensaje_reloj, evento_finalizado))

    dir_act = os.path.dirname(os.path.abspath(__file__))
    ffmpeg = os.path.join(dir_act, "ffmpeg.exe")
    nombre_base = os.path.splitext(archivo.file_name or "musica")[0]
    entrada = os.path.join(dir_act, f"in_{archivo.file_id}")
    salida = os.path.join(dir_act, f"{nombre_base}.mp3")
    foto_temp = os.path.join(dir_act, "portada.jpg")

    try:
        file = await context.bot.get_file(archivo.file_id)
        await file.download_to_drive(entrada)

        # Conversión de audio
        process = await asyncio.create_subprocess_exec(
            ffmpeg, '-i', entrada, '-vn', '-codec:a', 'libmp3lame', 
            '-aq', '6', '-ar', '44100', '-ac', '2', salida, '-y',
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        await process.communicate()

        # Carátula e Inyección
        url_foto = buscar_caratula_online(nombre_base)
        hay_foto = False
        if url_foto:
            img_data = requests.get(url_foto).content
            with open(foto_temp, 'wb') as f: f.write(img_data)
            
            audio = MP3(salida, ID3=ID3)
            try: audio.add_tags()
            except: pass
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data))
            audio.save(v2_version=3)
            hay_foto = True

    except Exception as e:
        print(f"Error: {e}")
    finally:
        evento_finalizado.set()
        await tarea_animacion
        
        try:
            await mensaje_reloj.delete()
            await mensaje_orden.delete()
        except: pass

        if os.path.exists(salida):
            with open(salida, 'rb') as f_audio:
                # Si tenemos foto, la enviamos también como thumbnail (miniatura)
                if hay_foto:
                    with open(foto_temp, 'rb') as f_thumb:
                        await update.message.reply_audio(
                            audio=f_audio,
                            thumbnail=f_thumb, # ESTO HACE QUE SE VEA EN EL CHAT
                            title=nombre_base,
                            performer="BAMF'UTURO.TC"
                        )
                else:
                    await update.message.reply_audio(
                        audio=f_audio,
                        title=nombre_base,
                        performer="BAMF'UTURO.TC"
                    )

        for f_path in [entrada, salida, foto_temp]:
            if os.path.exists(f_path): os.remove(f_path)

if __name__ == '__main__':
    print("------------------------------------------")
    print("SISTEMA BAMF'UTURO.TC - MINIATURAS ACTIVAS")
    print("------------------------------------------")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.AUDIO | filters.Document.ALL, convertir_a_mp3))
    app.run_polling(drop_pending_updates=True)
import http.server
import socketserver
import threading

def run_server():
    # Esto crea un servidor web básico para engañar a Render
    PORT = int(os.environ.get("PORT", 8080))
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        httpd.serve_forever()

# Iniciar el servidor en un hilo aparte antes de la última línea del bot
threading.Thread(target=run_server, daemon=True).start()

# Asegúrese de que esta sea la última línea de su código:
app.run_polling(drop_pending_updates=True)
