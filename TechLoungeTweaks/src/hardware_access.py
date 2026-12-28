
"""Local read-only command and opt-in MCP server. No listener, shell or WebView."""
import json
import os
import sys

import hardware_inspector
import hardware_reports as reports


def snapshot(issues=False):
    data=reports.public(hardware_inspector.scan())
    if issues:
        data['rows']=[r for r in data['rows'] if r['state'] in reports.ISSUES]
    return data


def rpc(msg):
    def error(code,message):
        return dict(jsonrpc='2.0',id=ident,error=dict(code=code,message=message))
    ident=msg.get('id') if isinstance(msg,dict) else None
    if (not isinstance(msg,dict) or msg.get('jsonrpc')!='2.0' or not isinstance(msg.get('method'),str)
            or type(ident) not in (int,str,type(None))):
        ident=None
        return error(-32600,'Invalid request')
    method=msg['method']
    if 'id' not in msg:
        return None
    params=msg.get('params',{})
    if not isinstance(params,dict):
        return error(-32602,'Invalid parameters')
    if method=='initialize':
        result=dict(protocolVersion='2025-06-18',capabilities={'tools':{}},
                    serverInfo={'name':'techlounge-hardware','version':'1.0'})
    elif method=='ping':
        result={}
    elif method=='tools/list':
        result=dict(tools=[dict(name=name,description=description,inputSchema=dict(type='object',properties={},additionalProperties=False),
                               annotations={'readOnlyHint':True,'destructiveHint':False,'openWorldHint':False})
                           for name,description in [('hardware_list','Local connections, speeds and device information.'),
                                                   ('hardware_issues','Local link, health and driver issues.')]])
    elif method=='tools/call':
        name=params.get('name')
        if name not in ('hardware_list','hardware_issues') or params.get('arguments',{})!={}:
            return error(-32602,'Unknown tool or arguments')
        try:
            data=snapshot(name=='hardware_issues')
            result=dict(content=[dict(type='text',text=json.dumps(data,ensure_ascii=False))],isError=False)
        except Exception:
            result=dict(content=[dict(type='text',text='Hardware scan unavailable.')],isError=True)
    else:
        return error(-32601,'Method not found')
    return dict(jsonrpc='2.0',id=ident,result=result)


def serve(source,sink):
    while reports.preferences()['mcp']:
        line=source.readline(65537)
        if not line or len(line)>65536 or not reports.preferences()['mcp']:
            break
        try:
            response=rpc(json.loads(line))
        except (ValueError,RecursionError):
            response={'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Invalid JSON'}}
        if response is not None:
            sink.write((json.dumps(response,allow_nan=False)+'\n').encode())
            sink.flush()


def _pipe(stream, handle, mode):
    if stream is not None:
        return stream.buffer
    # A frozen windowed app has no sys.stdout. Use only inherited redirected handles.
    import ctypes as c
    import msvcrt
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.GetStdHandle.restype=c.c_void_p
    value=kernel.GetStdHandle(handle)
    if not value or kernel.GetFileType(c.c_void_p(value)) not in (1,3):
        raise OSError('Redirect the command output to a file or pipe.')
    flags=os.O_BINARY | (os.O_WRONLY if mode=='wb' else os.O_RDONLY)
    return os.fdopen(msvcrt.open_osfhandle(value,flags),mode)


def entry(args):
    try:
        sink=_pipe(sys.stdout,-11,'wb')
        if args==['mcp']:
            if not reports.preferences()['mcp']:
                return 3
            serve(_pipe(sys.stdin,-10,'rb'),sink)
        elif len(args) in (1,2) and args[0] in ('list','issues') and (len(args)==1 or args[1] in ('json','csv','md')):
            text=reports.export(snapshot(args[0]=='issues'),args[1] if len(args)>1 else 'json')
            sink.write((text if text.endswith('\n') else text+'\n').encode('utf-8'))
            sink.flush()
        else:
            sink.write(b'Use --hardware list|issues [json|csv|md] or --hardware mcp\n')
            sink.flush()
            return 2
        return 0
    except Exception:
        # A GUI bootloader must never pop an error dialog in a command or agent session.
        return 1
