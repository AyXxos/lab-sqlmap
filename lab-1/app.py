"""Lab 1 : application VOLONTAIREMENT vulnérable à l'injection SQL.

Aucune dépendance. Écoute uniquement sur 127.0.0.1 : ne pas l'exposer.
"""

import hashlib
import html
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST, PORT = "127.0.0.1", 8000


def md5(texte):
    return hashlib.md5(texte.encode()).hexdigest()


def creer_base():
    """Base SQLite en mémoire, recréée à chaque démarrage. Données fictives."""
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(
        """
        CREATE TABLE produits (id INTEGER PRIMARY KEY, nom TEXT, prix REAL);
        CREATE TABLE utilisateurs (id INTEGER PRIMARY KEY, login TEXT, password TEXT, role TEXT);
        CREATE TABLE secrets (id INTEGER PRIMARY KEY, flag TEXT);
        """
    )
    db.executemany(
        "INSERT INTO produits VALUES (?, ?, ?)",
        [(1, "Clavier mécanique", 79.90), (2, "Souris sans fil", 29.50), (3, "Écran 27 pouces", 219.00)],
    )
    db.executemany(
        "INSERT INTO utilisateurs VALUES (?, ?, ?, ?)",
        [
            (1, "admin", md5("sunshine"), "admin"),
            (2, "alice", md5("password123"), "client"),
            (3, "bob", md5("qwerty"), "client"),
        ],
    )
    db.execute("INSERT INTO secrets VALUES (1, 'FLAG{premier_dump_avec_sqlmap}')")
    db.commit()
    return db


DB = creer_base()
VERROU = threading.Lock()


class Lab(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            self.repondre(
                200,
                "<h1>Boutique (lab 1)</h1><ul>"
                + "".join(f'<li><a href="/produit?id={i}">Produit {i}</a></li>' for i in (1, 2, 3))
                + "</ul>",
            )
        elif url.path == "/produit":
            self.produit(parse_qs(url.query).get("id", ["1"])[0])
        else:
            self.repondre(404, "<p>Page introuvable</p>")

    def produit(self, identifiant):
        # FAILLE VOLONTAIRE : le paramètre est concaténé dans la requête.
        requete = f"SELECT nom, prix FROM produits WHERE id = {identifiant}"
        try:
            with VERROU:
                lignes = DB.execute(requete).fetchall()
        except (sqlite3.Error, sqlite3.Warning) as erreur:
            self.repondre(500, f"<p>Erreur SQL : {html.escape(str(erreur))}</p>")
            return

        if not lignes:
            self.repondre(200, "<p>Aucun produit trouvé.</p>")
            return

        corps = "".join(
            f"<h2>{html.escape(str(nom))}</h2><p>Prix : {html.escape(str(prix))} €</p>" for nom, prix in lignes
        )
        self.repondre(200, corps)

    def repondre(self, code, corps):
        page = f'<!doctype html><meta charset="utf-8"><title>Lab 1</title>{corps}'.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


if __name__ == "__main__":
    print(f"Lab 1 sur http://{HOST}:{PORT}/  (Ctrl+C pour arrêter)")
    try:
        ThreadingHTTPServer((HOST, PORT), Lab).serve_forever()
    except KeyboardInterrupt:
        pass
