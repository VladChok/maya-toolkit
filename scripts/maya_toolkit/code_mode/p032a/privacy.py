"""Sanitize launch evidence; never collect license stores or full environment values."""
import re


def sanitize(text, roots=()):
    for root,alias in sorted(roots,key=lambda item:len(item[0]),reverse=True):
        for value in {root,root.replace('\\','/'),root.replace('\\','\\\\')}:
            text=text.replace(value,alias)
    text=re.sub(r'(?i)[A-Z]:[\\/]+Users[\\/]+[^\\/\s"\']+', '<USERPROFILE>',text)
    text=re.sub(r'(?i)Bearer\s+[A-Za-z0-9_.~+/-]+','Bearer <REDACTED>',text)
    text=re.sub(r'(?i)\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b','<EMAIL_REDACTED>',text)
    text=re.sub(r'(?i)(["\']?(?:access_token|refresh_token|id_token|password|serial_number|license_token)["\']?\s*[:=]\s*)["\']?[^\s,"\']+',r'\1<REDACTED>',text)
    return text
