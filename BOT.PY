import os
import subprocess
import time
import requests
import asyncio
import threading
import http.server
import socketserver
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, error
import yt_dlp

# --- CONFIGURACIÓN DE IDENTIDAD ---
TOKEN = '8392592923:AAEu06SwjWV0gBOrXahhZBkqVKhkeb5jfjQ'

# --- TRUCO PARA RENDER (SERVIDOR WEB FANTASMA) ---
def run_server():
    # Render asigna un puerto dinámico en la variable PORT
    PORT = int(os.environ.get("PORT", 8080))
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"BAMF'UTURO.TC - Puerto {PORT} activo para mantenimiento")
        httpd.serve_forever()

# Iniciamos el servidor en un hilo separado antes de arrancar el bot
threading.Thread(target=run_server, daemon=True).start()

# --- FUNCIONES DE PROCESAMIENTO ---
def buscar_caratula_online(nombre_cancion):
    try:
        url = f"https://itunes.apple.com/search?term={nombre_cancion}&entity=song&limit=1"
        response = requests.get(url, timeout=10).json()
        if response['resultCount'] > 0:
            return response['results'][0]['artworkUrl100'].replace('100x100bb', '600x600bb')
    except: return None
    return None

async def animar_reloj_inifinito(mensaje_reloj, evento_finalizado):
    relojes = ["⏳", "⌛"]
    idx = 0
    while not evento_finalizado.is_set():
        try:
            await mensaje_reloj.edit_text(relojes[idx % 2])
            idx += 1
            await asyncio.sleep(1.2)
        except:
            await asyncio.sleep(2)
            continue

async def procesar_y_enviar(update, context, ruta_entrada, nombre_base):
    mensaje_orden = await update.message.reply_text("ORDEN EN PROCESO... TRANSFORMANDO MUSICA")
    mensaje_reloj = await update.message.reply_text("⏳")
    evento_finalizado = asyncio.Event()
    tarea_animacion = asyncio.create_task(animar_reloj_inifinito(mensaje_reloj, evento_finalizado))

    ffmpeg = "ffmpeg" # Comando estándar para Linux en Render
    dir_act = os.getcwd()
    salida = os.path.join(dir_act, f"{nombre_base}.mp3")
    foto_temp = os.path.join(dir_act, "portada.jpg")

    try:
        # Conversión a MP3
        process = await asyncio.create_subprocess_exec(
            ffmpeg, '-i', ruta_entrada, '-vn', '-codec:a', 'libmp3lame', 
            '-aq', '6', '-ar', '44100', '-ac', '2', salida, '-y',
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        await process.communicate()

        # Arte de carátula
        url_foto = buscar_caratula_online(nombre_base)
        hay_foto = False
        if url_foto:
            try:
                img_data = requests.get(url_foto, timeout=10).content
                with open(foto_temp, 'wb') as f: f.write(img_data)
                audio = MP3(salida, ID3=ID3)
                if not audio.tags: audio.add_tags()
                audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data))
                audio.save(v2_version=3)
                hay_foto = True
            except: pass

        evento_finalizado.set()
        await tarea_animacion
        await mensaje_reloj.delete()
        await mensaje_orden.delete()

        if os.path.exists(salida):
            with open(salida, 'rb') as f_audio:
                thumb = open(foto_temp, 'rb') if hay_foto else None
                await update.message.reply_audio(
                    audio=f_audio, thumbnail=thumb, 
                    title=nombre_base, performer="BAMF'UTURO.TC"
                )
                if thumb: thumb.close()
    finally:
        evento_finalizado.set()
        for f in [ruta_entrada, salida, foto_temp]:
            if os.path.exists(f): 
                try: os.remove(f)
                except: pass

async def manejar_entrada(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    archivo = update.message.audio or update.message.document
    dir_act = os.getcwd()

    if archivo:
        ruta_temp = os.path.join(dir_act, f"in_{archivo.file_id}")
        file = await context.bot.get_file(archivo.file_id)
        await file.download_to_drive(ruta_temp)
        await procesar_y_enviar(update, context, ruta_temp, os.path.splitext(archivo.file_name or "musica")[0])

    elif texto and ("youtube.com" in texto or "youtu.be" in texto):
        await update.message.reply_text("Detectado enlace de YouTube. Iniciando descarga directa... 📡")
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(dir_act, 'dl_%(title)s.%(ext)s'),
            'quiet': True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(texto, download=True)
                ruta_descarga = ydl.prepare_filename(info)
                await procesar_y_enviar(update, context, ruta_descarga, info.get('title', 'musica'))
        except Exception as e:
            await update.message.reply_text(f"Error en descarga: {str(e)}")

# --- INICIO DEL SISTEMA ---
if __name__ == '__main__':
    print("---------------------------------------")
    print("SISTEMA BAMF'UTURO.TC - MINIATURAS ACTIVAS")
    print("MODO INTEGRADO ACTIVO EN LA NUBE")
    print("---------------------------------------")
    
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.AUDIO | filters.Document.ALL | filters.TEXT, manejar_entrada))
    
    # Esta línea mantiene el bot escuchando mensajes
    app.run_polling(drop_pending_updates=True)
