"""
Vérifie une session juste après l'enregistrement : les 12 frappes sont-elles toutes détectées,
et chaque pic tombe-t-il au moment où sa zone a été annoncée ?

La détection est la même que dans les notebooks : seuil = facteur x maximum de l'amplitude
au repos (par défaut data/hf800_coin_repos.csv), et au moins 1,2 s entre deux pics.

Exemples, depuis la racine du dépôt :
  python src/verifier_session.py data/hf800_coin_session_12.csv
  python src/verifier_session.py data/hf800_coin_session_12.csv --facteur 2.5 --sans-figure
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

AXES = ["x_g", "y_g", "z_g"]


def charger(chemin):
    df = pd.read_csv(chemin)
    a = df[AXES].values.astype(float)
    amp = np.sqrt(((a - a.mean(axis=0)) ** 2).sum(axis=1))
    fs = 1 / np.median(np.diff(df["t_s"].values))
    return amp, fs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("session")
    p.add_argument("--repos", default="data/hf800_coin_repos.csv")
    p.add_argument("--facteur", type=float, default=3.0)
    p.add_argument("--distance-s", type=float, default=1.2)
    p.add_argument("--sans-figure", action="store_true")
    args = p.parse_args()

    chemin = Path(args.session)
    meta = json.loads(chemin.with_suffix(".json").read_text())
    ordre = meta["ordre"]

    amp_repos, _ = charger(args.repos)
    seuil = args.facteur * amp_repos.max()
    amp, fs = charger(chemin)
    pics, props = find_peaks(amp, height=seuil, distance=int(args.distance_s * fs))
    t = np.arange(len(amp)) / fs
    attendus = meta["depart_s"] + np.arange(len(ordre)) * meta["intervalle_s"]

    print(f"Session : {chemin.name} | participant {meta['participant']} | fs = {fs:.1f} Hz")
    print(f"Seuil : {seuil:.4f} g ({args.facteur} x max du repos {amp_repos.max():.4f} g)\n")
    print(" n°  zone  annoncée(s)  pic détecté(s)  décalage(s)  hauteur(g)  marge/seuil")

    # Associe chaque frappe annoncée au pic le plus proche (fenêtre de ±0,9 s)
    problemes = 0
    utilises = set()
    for k, (z, ta) in enumerate(zip(ordre, attendus), 1):
        proches = [i for i, pk in enumerate(pics) if abs(t[pk] - ta) < 0.9 and i not in utilises]
        if not proches:
            print(f"{k:3d}  {z:4d}  {ta:10.2f}   ---- MANQUÉE ----")
            problemes += 1
            continue
        i = min(proches, key=lambda i: abs(t[pics[i]] - ta))
        utilises.add(i)
        h = props["peak_heights"][i]
        marge = h / seuil
        alerte = "  <- faible" if marge < 1.3 else ""
        print(f"{k:3d}  {z:4d}  {ta:10.2f}  {t[pics[i]]:13.2f}  {t[pics[i]] - ta:+10.2f}  "
              f"{h:10.4f}  {marge:9.1f}x{alerte}")

    parasites = [t[pics[i]] for i in range(len(pics)) if i not in utilises]
    for tp in parasites:
        print(f"  pic PARASITE à {tp:.2f} s (aucune frappe annoncée à ce moment)")
    problemes += len(parasites)

    decalages = [t[pics[i]] - a for i, a in zip(sorted(utilises), attendus)] if utilises else []
    print()
    if problemes == 0 and len(pics) == len(ordre):
        print(f"OK : {len(pics)}/{len(ordre)} frappes détectées, décalage moyen "
              f"{np.mean(decalages):+.2f} s (écart-type {np.std(decalages):.2f} s).")
    else:
        print(f"PROBLÈME : {len(pics)} pics pour {len(ordre)} frappes "
              f"({problemes} anomalie(s)). Refaire la session, ou essayer un autre --facteur.")

    if not args.sans_figure:
        import matplotlib.pyplot as plt
        plt.figure(figsize=(13, 3.5))
        plt.plot(t, amp, lw=.6, label="amplitude globale")
        plt.axhline(seuil, color="k", ls="--", lw=.8, label="seuil")
        for ta, z in zip(attendus, ordre):
            plt.axvline(ta, color="green", alpha=.3)
            plt.text(ta, seuil * 0.4, f"z{z}", color="green", ha="center")
        plt.plot(t[pics], amp[pics], "rv", label="pics détectés")
        plt.xlabel("t (s)"); plt.ylabel("g"); plt.legend(loc="upper right")
        plt.title(f"{chemin.name} : {len(pics)} pics pour {len(ordre)} frappes "
                  "(vert = moment annoncé)")
        plt.tight_layout(); plt.show()


if __name__ == "__main__":
    main()
