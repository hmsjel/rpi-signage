# -*- coding: utf-8 -*-
import socket

from flask import (
    Blueprint,
    render_template,
)

from datetime import datetime

from database.db import get_db_connection

from database.settings import (
    get_indstilling,
    get_billed_sekunder,
    get_ticker_sekunder,
    get_dr_interval_sekunder,
    get_dr_antal,
)

from services.media import (
    hent_lokale_nyheder,
)

from config import VEJR_BY


screen_bp = Blueprint(
    "screen",
    __name__
)


def hent_lokal_ip():
    try:
        s = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "Ingen netvaerk"


@screen_bp.route("/")
def skaerm():

    lokal_ip = hent_lokal_ip()

    conn = get_db_connection()

    try:

        idag = datetime.now().strftime(
            "%Y-%m-%d"
        )

        aktive_medier = conn.execute("""
            SELECT filnavn
            FROM medier

            WHERE aktiv = 1

                AND (
                    start_dato IS NULL
                    OR start_dato = ''
                    OR start_dato <= ?
                )

                AND (
                    udloebs_dato IS NULL
                    OR udloebs_dato = ''
                    OR udloebs_dato >= ?
                )

            ORDER BY id ASC
        """, (idag, idag)).fetchall()

        lokale_nyheder = (
            hent_lokale_nyheder(conn)
        )

        billed_sekunder = (
            get_billed_sekunder(conn)
        )

        ticker_sekunder = (
            get_ticker_sekunder(conn)
        )

        dr_interval_sekunder = (
            get_dr_interval_sekunder(conn)
        )

        dr_antal = (
            get_dr_antal(conn)
        )

        sidebar_bredde = (
            get_indstilling(
                conn,
                "sidebar_bredde",
                200
            )
        )

        ticker_hoejde = (
            get_indstilling(
                conn,
                "ticker_hoejde",
                60
            )
        )

        vis_ticker = (
            get_indstilling(
                conn,
                "vis_ticker",
                "1"
            )
        )

        program_url = (
            get_indstilling(
                conn,
                "program_url",
                "https://appadmin.purposeit.dk/program?id=36&columnWidth=200&height=800&trackName=Hovedprogram&allowToChangeProgramView=false&defaultProgramView=calendar&buttonColor=1632a8&buttonIconColor=white&includeCollectiveTrack=true&fromdate=1/7/2026&todate=30/7/2026"
            )
        )

        vis_program = (
            get_indstilling(
                conn,
                "vis_program",
                "1"
            )
        )

    finally:
        conn.close()

    return render_template(
        "skaerm.html",

        medier=aktive_medier,

        nyheder=lokale_nyheder,

        temp="--\u00b0C",

        beskrivelse="Henter vejr...",

        by=VEJR_BY,

        sekunder=billed_sekunder,

        ticker_sekunder=ticker_sekunder,

        dr_interval_sekunder=(
            dr_interval_sekunder
        ),

        dr_antal=dr_antal,

        sidebar_bredde=sidebar_bredde,

        ticker_hoejde=ticker_hoejde,

        vis_ticker=str(vis_ticker),

        program_url=program_url,

        vis_program=str(vis_program),

        lokal_ip=lokal_ip,

        ikon="cloud-sun"
    )
