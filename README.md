# Bot TRAP 4+ · BingX → Telegram

Al cierre de cada vela revisa **todos los futuros perpetuos USDT de BingX** y, si hay señal
TRAP 4+, te manda a Telegram la **orden límite, el stop y el objetivo**.
No opera solo ni necesita claves de BingX.

## Puesta en marcha

**1. Telegram**
1. Habla con `@BotFather`, envía `/newbot` y copia el **token**.
2. Escribe cualquier mensaje a tu bot nuevo.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia el número de `"chat":{"id":...}`.
   Para un canal o grupo, añade el bot como administrador (el id empieza por `-100`).

**2. GitHub**: crea un repositorio (mejor privado) y sube **el contenido** de esta carpeta a la
raíz (no el zip). Nunca subas tu token.

**3. Railway**
1. *New Project → Deploy from GitHub repo* y elige el repositorio. Detecta el `Dockerfile` solo.
2. En *Variables* añade `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, y despliega.
3. Recomendado: añade un **Volume** al servicio (ruta `/data`). Sin él, cada redespliegue olvida
   las señales que estaba siguiendo.

Si todo va bien recibirás **"🤖 Bot TRAP 4+ en marcha"**. En los logs verás una línea por escaneo.

## Cómo operar una señal

1. En BingX: Futuros USDT-M, busca el contrato.
2. Crea una orden **Límite** con el precio "Orden límite".
3. Pon **stop loss** y **take profit** en la misma orden con los precios del mensaje.
4. Si llega **"CANCELA la orden límite"**, cancélala.

Los avisos de seguimiento (cancelar, objetivo, stop) se calculan con las velas de BingX y llegan
al cierre de vela. El bot no ve tu cuenta.

## Variables

Todas están en `.env.example`. Las de la estrategia se llaman como en TradingView.

| Variable | Por defecto | Para qué |
|---|---|---|
| `TEMPORALIDADES` | `15m` | De `5m` a `1d`, varias con comas: `15m,1h,4h` |
| `VOLUMEN_24H_MIN` | `0` | Ignora contratos con poco volumen (USDT). Prueba `1000000` |
| `EXCLUIR` | | Monedas que no quieres: `DOGE,PEPE` |
| `INCLUIR_TRADFI` | `false` | Añade acciones, índices, materias primas y divisas |
| `RETROCESO_ENTRADA` | `0` | `0`: límite al cierre de la vela. `0.25`: un 25 % del camino hacia el stop (mejor precio, menos ejecuciones) |
| `VELAS_VALIDEZ` | `3` | Velas que puede esperar la orden |
| `AVISOS_SEGUIMIENTO` | `true` | Avisos de cancelar, objetivo y stop |
| `CAPITAL_USDT` | `0` | Si lo pones, el mensaje indica el tamaño de la orden |
| `RIESGO_PCT` | `1` | % del capital que se pierde si salta el stop |
| `ZONA_HORARIA` | `Europe/Madrid` | Horas de los mensajes |
| `BINGX_DOMINIO` | `bingx.com` | Alternativa oficial: `bingx.pro` |

## Probar en tu ordenador

```bash
pip install -r requirements.txt
SIMULAR=true python main.py          # imprime los mensajes en vez de enviarlos
python -m unittest discover -s tests -v
```

## Si algo falla

- **"No puedo leer BingX" / error 403**: BingX no admite usuarios de EE. UU., Países Bajos ni
  Singapur, y ahí están las regiones de Railway. Si bloquea también la API pública, prueba
  `BINGX_DOMINIO=bingx.pro`, otra región, o ejecuta este `Dockerfile` en un servidor de un país
  admitido.
- **No llegan señales**: puede pasar un buen rato sin ninguna; los filtros son estrictos. Con más
  temporalidades habrá más.
- **Difiere de TradingView**: compara con el gráfico `BINGX:XXXUSDT.P`, misma temporalidad y
  ajustes. El bot usa las últimas 600 velas y solo velas cerradas.

## Aviso

Las señales no garantizan beneficios y esto no es asesoramiento financiero. Pasa antes el backtest
en TradingView y empieza con poco. En un desplome pueden llegar muchas señales a la vez en la misma
dirección: abrirlas todas multiplica el riesgo.
