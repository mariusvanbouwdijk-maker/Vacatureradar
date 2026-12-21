"""Versleutelt de gegevens zodat alleen iemand met het wachtwoord ze kan lezen. De browser gebruikt dezelfde methode."""
import base64, gzip, json, os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

RONDES = 600_000
b64 = lambda b: base64.b64encode(b).decode()
un = base64.b64decode


def sleutel(wachtwoord, zout):
    return PBKDF2HMAC(hashes.SHA256(), 32, zout, RONDES).derive(wachtwoord.strip().encode())


def dicht(obj, key, zout):
    iv = os.urandom(12)
    ruw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), 9)
    return {"v": 1, "rondes": RONDES, "zout": b64(zout), "iv": b64(iv), "data": b64(AESGCM(key).encrypt(iv, ruw, None))}


def open_(pak, key):
    return json.loads(gzip.decompress(AESGCM(key).decrypt(un(pak["iv"]), un(pak["data"]), None)))
