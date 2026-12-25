"""run.py V4 — веб + бот + keep-alive в одном процессе.
Бот изолирован: его падение не роняет веб/деплой, полный traceback в логи."""
import os, asyncio, logging, traceback
import aiohttp
import uvicorn

logging.basicConfig(level=logging.INFO)
log = logging.getLogger('run')
URL = os.getenv('WEBAPP_URL', '').rstrip('/')

async def bot_supervisor():
    while True:
        try:
            from bot import main as bot_main
            await bot_main()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.error('BOT CRASH (retry in 15s):\n' + traceback.format_exc())
            await asyncio.sleep(15)

async def keepalive():
    if not URL:
        log.warning('WEBAPP_URL not set — keepalive off')
        return
    await asyncio.sleep(20)
    while True:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as s:
                async with s.get(URL + '/api/health') as r:
                    log.info('keepalive %s', r.status)
        except Exception as e:
            log.warning('keepalive failed %r', e)
        await asyncio.sleep(600)

async def main():
    port = int(os.getenv('PORT', '8000'))
    cfg = uvicorn.Config('server:app', host='0.0.0.0', port=port, log_level='info')
    srv = uvicorn.Server(cfg)
    log.info('RUN.PY V4 starting web+bot+keepalive')
    await asyncio.gather(srv.serve(), bot_supervisor(), keepalive())

if __name__ == '__main__':
    asyncio.run(main())