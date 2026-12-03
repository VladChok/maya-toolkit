"""Two authenticated, bounded actions on the existing P04 HTTP handler."""
from .authority import Refused, require

PREFIX = '/v1/forge/live/1/'


def dispatch(handler, live, port, strict_json):
    try:
        path = handler.path
        require(path in (PREFIX+'panel', PREFIX+'client') and handler.command == 'POST','ROUTE')
        h = handler.headers
        require(h.get_all('Host') == ['127.0.0.1:'+str(port)] and not h.get_all('Origin')
                and not h.get_all('Transfer-Encoding') and h.get_all('Content-Type') == ['application/json'], 'HEADERS')
        auth = h.get_all('Authorization') or []
        require(len(auth)==1 and auth[0].startswith('FORGE-Live '), 'CREDENTIAL')
        lengths = h.get_all('Content-Length') or []
        require(len(lengths)==1 and lengths[0].isascii() and lengths[0].isdigit()
                and 0 < int(lengths[0]) <= 1400,'SIZE')
        size = int(lengths[0])
        raw = handler.rfile.read(size)
        require(len(raw)==size,'SIZE')
        message = strict_json(raw)
        method = live.panel if path.endswith('/panel') else live.client
        reply = method(auth[0][11:], message)
        code = 200
    except Refused as e:
        code,reply = 403, {'state':'HOLD','reason':str(e)}
    except (KeyError,ValueError,TypeError,RecursionError,OverflowError,TimeoutError):
        code,reply = 400, {'state':'HOLD','reason':'INVALID_REQUEST'}
    handler.close_connection = True
    handler.reply(code,reply)
