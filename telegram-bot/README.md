# Bot de Telegram para Connexion Niveau 2

El bot envía la imagen de una página cuando recibe su número impreso. Usa Python 3 y no requiere paquetes adicionales.

## Configuración

Desde la carpeta `telegram-bot`, copia `.env.example` a `.env` y escribe en `TELEGRAM_BOT_TOKEN` el token de BotFather.

1. Deja `TELEGRAM_CHAT_ID` vacío e inicia el bot con `python bot.py`.
2. Envía `/start` al bot en Telegram. Copia el identificador de chat que te responda.
3. Detén el proceso con Ctrl+C, guarda ese identificador en `TELEGRAM_CHAT_ID` e inicia el bot de nuevo.

Solo el chat configurado podrá solicitar páginas. Envía un número del 1 al 307 para recibir la imagen correspondiente.

`PAGES_DIR` puede indicar otra carpeta. Las rutas relativas se resuelven desde `telegram-bot`. `PAGE_OFFSET` convierte el número impreso al número del archivo y `PAGE_LAST` limita la última página. Los valores del ejemplo corresponden a este libro.

El archivo `.env` contiene credenciales y está excluido de Git.
