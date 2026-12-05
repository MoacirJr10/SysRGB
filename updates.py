# SPDX-License-Identifier: GPL-3.0-only
"""Consulta manual de releases; nenhuma atualização é executada automaticamente."""
import json
import re
import urllib.error
import urllib.request
from version import __version__

REPOSITORY='MoacirJr10/SysRGB'
API=f'https://api.github.com/repos/{REPOSITORY}/releases/latest'


def version_tuple(value):
    match=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',value)
    if not match:raise ValueError('A release precisa usar uma versão estável no formato X.Y.Z')
    return tuple(map(int,match.groups()))


def check_release(opener=None):
    opener=opener or urllib.request.urlopen
    request=urllib.request.Request(API,headers={'Accept':'application/vnd.github+json','User-Agent':f'SysRGB/{__version__}'})
    try:
        with opener(request,timeout=8) as response:
            raw=response.read(256*1024+1)
        if len(raw)>256*1024:raise ValueError('Resposta da release excede o limite')
        data=json.loads(raw)
        tag=data['tag_name']
        latest=version_tuple(tag)
        return {'installed':__version__,'latest':tag,'update_available':latest>version_tuple(__version__),
                'url':f'https://github.com/{REPOSITORY}/releases/tag/{tag}','command':'sysrgb atualizar'}
    except urllib.error.HTTPError as error:
        if error.code==404:return {'installed':__version__,'latest':None,'message':'Ainda não há release estável publicada.'}
        raise RuntimeError(f'GitHub retornou HTTP {error.code}') from error
    except (OSError,ValueError,KeyError,TypeError) as error:
        raise RuntimeError('Não foi possível consultar as releases. Verifique a conexão e tente novamente.') from error
