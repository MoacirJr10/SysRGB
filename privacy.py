# SPDX-License-Identifier: GPL-3.0-only
"""Exportação compartilhável; perfis usados no controle permanecem locais."""
import re


def shareable_snapshot(value):
    """Remove identificadores diretos; revisar texto livre antes de publicar."""
    identifiers = {}
    def visit(item, key=''):
        if key.lower() in {'serial','serial_number','hostname','username','email','token','password','secret','location'}:
            return '[omitido]'
        if key == 'id' and isinstance(item,str):
            return identifiers.setdefault(item, f'device-{len(identifiers)+1:03d}')
        if isinstance(item,dict):return {k:visit(v,k) for k,v in item.items()}
        if isinstance(item,list):return [visit(x) for x in item]
        if isinstance(item,str):
            item=re.sub(r'/home/[^/\s]+','~',item)
            item=re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b','[email omitido]',item)
            item=re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b','[IP omitido]',item)
            return item
        return item
    return visit(value)
