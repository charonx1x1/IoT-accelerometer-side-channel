"""
Enregistre une session avec le sketch acquisition_800hz.ino.

- lance l'enregistrement sur l'Arduino ;
- affiche au bon moment la zone à frapper (une frappe toutes les 2 s par défaut) ;
- récupère les mesures et les enregistre au format CSV : t_s,x_g,y_g,z_g ;
- écrit à côté un fichier .json avec l'ordre des zones, le participant et la fréquence mesurée.

Installation :  pip install pyserial
Exemples :
  Repos (aucune frappe, ne pas toucher la table) :
    python enregistrer_session.py --port /dev/ttyACM0 --sortie data/hf800_repos.csv --duree 10
  Session de 12 frappes :
    python enregistrer_session.py --port /dev/ttyACM0 --sortie data/hf800_session_1.csv \\
        --participant A --ordre 3 1 4 2 2 4 1 3 4 2 3 1
  Sans --ordre, un ordre aléatoire équilibré (3 frappes par zone) est tiré et enregistré.
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import serial


def attendre(ser, debut, timeout=30):
    fin = time.monotonic() + timeout
    autres = 0
    while time.monotonic() < fin:
        ligne = ser.readline().decode(errors="ignore").strip()
        if ligne:
            if ligne.startswith(debut):
                return ligne
            if ligne.startswith("#"):
                print("  Arduino", ligne)
            else:
                autres += 1
    sys.exit(f"Pas de réponse « {debut} » de l'Arduino ({autres} lignes de données inattendues reçues).\n"
             "Appuyer une fois sur le bouton reset de la carte, attendre 3 s, puis relancer.")


def carte_libre(ser, timeout=60):
    """Envoie « p » jusqu'à ce que la carte réponde « # Pret ».
    Si elle termine encore un enregistrement précédent, on vide ses données en attendant."""
    fin = time.monotonic() + timeout
    prochain_ping, videes, signale = 0.0, 0, False
    while time.monotonic() < fin:
        if time.monotonic() >= prochain_ping:
            ser.write(b"p\n")
            prochain_ping = time.monotonic() + 1.0
        ligne = ser.readline().decode(errors="ignore").strip()
        if ligne == "# Pret":
            time.sleep(0.2)
            ser.reset_input_buffer()
            if videes:
                print(f"  ({videes} lignes d'un enregistrement précédent ont été ignorées)")
            return
        if ligne and not ligne.startswith("#"):
            videes += 1
            if not signale:
                print("  La carte est encore occupée par un enregistrement précédent, attente...")
                signale = True
    sys.exit("La carte ne répond pas. Vérifier que acquisition_800hz.ino (version avec la commande p) "
             "est bien téléversé, appuyer sur reset, puis relancer.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", required=True)
    p.add_argument("--sortie", required=True, help="ex : data/hf800_session_1.csv")
    p.add_argument("--duree", type=float, default=25.0)
    p.add_argument("--depart", type=float, default=1.5, help="instant de la 1re frappe (s)")
    p.add_argument("--intervalle", type=float, default=2.0, help="temps entre deux frappes (s)")
    p.add_argument("--ordre", nargs="*", type=int, help="zones dans l'ordre de frappe")
    p.add_argument("--participant", default="A")
    p.add_argument("--repos", action="store_true", help="enregistrement sans frappe")
    args = p.parse_args()

    repos = args.repos or "repos" in Path(args.sortie).stem
    if repos:
        ordre = []
    elif args.ordre:
        ordre = args.ordre
    else:
        ordre = [1, 2, 3, 4] * 3
        random.shuffle(ordre)

    if ordre and args.depart + (len(ordre) - 1) * args.intervalle > args.duree - 0.5:
        sys.exit("Durée trop courte pour toutes les frappes : augmenter --duree ou réduire --intervalle.")

    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)

    with serial.Serial(args.port, 115200, timeout=1) as ser:
        time.sleep(1)
        carte_libre(ser)
        print("Préparez-vous..." if ordre else "Ne touchez pas la table pendant l'enregistrement.")
        time.sleep(1)
        ser.write(f"s{args.duree}\n".encode())
        attendre(ser, "# GO", timeout=5)
        t0 = time.monotonic()

        for k, zone in enumerate(ordre):
            cible = t0 + args.depart + k * args.intervalle
            # annonce 0,8 s avant la frappe
            while time.monotonic() < cible - 0.8:
                time.sleep(0.01)
            print(f"\a  Frappe {k + 1:2d}/{len(ordre)} -> ZONE {zone}")
            while time.monotonic() < cible:
                time.sleep(0.005)
        print("Enregistrement en cours, transfert des données...")

        entete = attendre(ser, "t_s", timeout=args.duree + 30)
        lignes = [entete]
        fs, info_fin = None, ""
        while True:
            ligne = ser.readline().decode(errors="ignore").strip()
            if not ligne:
                continue
            if ligne.startswith("# FIN"):
                info_fin = ligne
                fs = float(ligne.split("fs_mesuree=")[1].split()[0])
                break
            if ligne.startswith("#"):
                print("  Arduino", ligne)
                continue
            lignes.append(ligne)
        suite = ser.read(300).decode(errors="ignore")
        if "ATTENTION" in suite:
            print("  ATTENTION : l'Arduino signale des échantillons manqués.")

    sortie.write_text("\n".join(lignes) + "\n")
    meta = {"fichier": sortie.name, "participant": args.participant, "ordre": ordre,
            "fs_mesuree": fs, "duree_s": args.duree, "depart_s": args.depart,
            "intervalle_s": args.intervalle, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "info_arduino": info_fin}
    sortie.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"{len(lignes) - 1} échantillons enregistrés dans {sortie} (fs mesurée = {fs} Hz)")
    print(f"Métadonnées -> {sortie.with_suffix('.json')}")


if __name__ == "__main__":
    main()
