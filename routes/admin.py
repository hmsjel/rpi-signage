# -*- coding: utf-8 -*-
import os
import subprocess
import shutil
import uuid

from datetime import datetime, date

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    jsonify,
    session,
    current_app,
    send_from_directory,
)

from werkzeug.utils import secure_filename

from database.db import get_db_connection

from database.settings import (
    get_indstilling,
    set_indstilling,
    get_billed_sekunder,
    get_ticker_sekunder,
    get_dr_interval_sekunder,
    get_dr_antal,
)

from services.media import (
    allowed_file,
    hent_alle_nyheder_til_admin,
)

from services.rss import (
    reset_news_cache,
)

from config import (
    VEJR_BY,
    BASE_DIR,
    DR_RSS_URL,
)


admin_bp = Blueprint(
    "admin",
    __name__,
)


# ============================================================
# AUTOMATISK UDLOEB
# ============================================================

def opdater_udloebne_medier(conn):
    i_dag = date.today().isoformat()

    conn.execute(
        """
        UPDATE medier
        SET aktiv = 0
        WHERE udloebs_dato IS NOT NULL
        AND udloebs_dato != ''
        AND udloebs_dato < ?
        """,
        (i_dag,)
    )

    conn.commit()


# ============================================================
# ADMIN
# ============================================================

@admin_bp.route(
    "/admin",
    methods=["GET", "POST"]
)
def admin():

    if not session.get("logget_ind"):
        return redirect(
            url_for("auth.login")
        )

    # --------------------------------------------------------
    # VEJRBYER
    # --------------------------------------------------------

    byer_koordinater = {
        "Skovgaarde": {
            "lat": "56.50941163",
            "lon": "10.5417551"
        },
        "Aarhus": {
            "lat": "56.1567",
            "lon": "10.2108"
        },
        "Randers": {
            "lat": "56.4607",
            "lon": "10.0357"
        },
        "Grenaa": {
            "lat": "56.4158",
            "lon": "10.8783"
        },
        "Ebeltoft": {
            "lat": "56.1952",
            "lon": "10.6831"
        },
        "K\u00f8benhavn": {
            "lat": "55.6761",
            "lon": "12.5683"
        },
        "Aalborg": {
            "lat": "57.0488",
            "lon": "9.9217"
        },
        "Odense": {
            "lat": "55.4038",
            "lon": "10.4024"
        },
    }

    conn = get_db_connection()

    try:

        opdater_udloebne_medier(conn)

        # ====================================================
        # POST
        # ====================================================

        if request.method == "POST":

            # ------------------------------------------------
            # NY LOKAL NYHED
            # ------------------------------------------------

            if "nyhed_tekst" in request.form:

                tekst = request.form.get(
                    "nyhed_tekst",
                    ""
                ).strip()

                if tekst:

                    conn.execute(
                        """
                        INSERT INTO ticker (
                            tekst
                        )
                        VALUES (?)
                        """,
                        (tekst,)
                    )

                    conn.commit()

            # ------------------------------------------------
            # UPLOAD MEDIE
            # ------------------------------------------------

            elif "medie_fil" in request.files:

                fil = request.files[
                    "medie_fil"
                ]

                start = request.form.get(
                    "start_dato",
                    ""
                ).strip()

                udloeb = request.form.get(
                    "udloeb_dato",
                    ""
                ).strip()

                if (
                    fil
                    and fil.filename
                    and allowed_file(
                        fil.filename
                    )
                ):

                    original_filnavn = (
                        secure_filename(
                            fil.filename
                        )
                    )

                    if not original_filnavn:
                        return redirect(
                            url_for(
                                "admin.admin"
                            )
                        )

                    filnavn, filendelse = os.path.splitext(
                        original_filnavn
                    )

                    unikt_id = uuid.uuid4().hex[:8]

                    filnavn = (
                        f"{filnavn}_"
                        f"{unikt_id}"
                        f"{filendelse.lower()}"
                    )

                    upload_folder = (
                        current_app.config[
                            "UPLOAD_FOLDER"
                        ]
                    )

                    filsti = os.path.join(
                        upload_folder,
                        filnavn
                    )

                    fil.save(filsti)

                    aktiv = 1

                    if udloeb:

                        if (
                            udloeb
                            < date.today().isoformat()
                        ):
                            aktiv = 0

                    conn.execute(
                        """
                        INSERT INTO medier (
                            filnavn,
                            aktiv,
                            start_dato,
                            udloebs_dato
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            filnavn,
                            aktiv,
                            start or None,
                            udloeb or None
                        )
                    )

                    conn.commit()

            # ------------------------------------------------
            # BILLEDHASTIGHED
            # ------------------------------------------------

            elif "billed_sekunder" in request.form:

                try:

                    value = int(
                        request.form[
                            "billed_sekunder"
                        ]
                    )

                    if 1 <= value <= 120:

                        set_indstilling(
                            conn,
                            "billed_sekunder",
                            value
                        )

                        conn.commit()

                except (
                    ValueError,
                    TypeError,
                ):
                    pass

            # ------------------------------------------------
            # TICKERHASTIGHED
            # ------------------------------------------------

            elif "ticker_sekunder" in request.form:

                try:

                    value = int(
                        request.form[
                            "ticker_sekunder"
                        ]
                    )

                    if 5 <= value <= 300:

                        set_indstilling(
                            conn,
                            "ticker_sekunder",
                            value
                        )

                        conn.commit()

                except (
                    ValueError,
                    TypeError,
                ):
                    pass

            # ------------------------------------------------
            # SKJUL / VIS NYHEDSBJAELKE
            # ------------------------------------------------

            elif "vis_ticker" in request.form:

                val = (
                    "1"
                    if request.form.get("vis_ticker") == "1"
                    else "0"
                )

                set_indstilling(
                    conn,
                    "vis_ticker",
                    val
                )

                conn.commit()

            # ------------------------------------------------
            # SLAA RSS TIL / FRA
            # ------------------------------------------------

            elif "vis_rss" in request.form:

                val = (
                    "1"
                    if request.form.get("vis_rss") == "1"
                    else "0"
                )

                set_indstilling(
                    conn,
                    "vis_rss",
                    val
                )

                conn.commit()
                reset_news_cache()

            # ------------------------------------------------
            # VINDUESSTOERRELSER
            # ------------------------------------------------

            elif "sidebar_bredde" in request.form:

                try:

                    s_bredde = int(
                        request.form[
                            "sidebar_bredde"
                        ]
                    )

                    t_hoejde = int(
                        request.form[
                            "ticker_hoejde"
                        ]
                    )

                    if 100 <= s_bredde <= 800:

                        set_indstilling(
                            conn,
                            "sidebar_bredde",
                            s_bredde
                        )

                    if 30 <= t_hoejde <= 300:

                        set_indstilling(
                            conn,
                            "ticker_hoejde",
                            t_hoejde
                        )

                    conn.commit()

                except (
                    ValueError,
                    TypeError,
                    KeyError,
                ):
                    pass

            # ------------------------------------------------
            # PROGRAM (SIDEPANEL)
            # ------------------------------------------------

            elif "program_id" in request.form:

                p_id = request.form.get("program_id", "36").strip()
                p_track = request.form.get("program_track", "").strip()
                p_view = request.form.get("program_view", "calendar").strip()
                p_from = request.form.get("program_from", "").strip()
                p_to = request.form.get("program_to", "").strip()
                p_height = request.form.get("program_height", "700").strip()

                set_indstilling(conn, "program_id", p_id)
                set_indstilling(conn, "program_track", p_track)
                set_indstilling(conn, "program_view", p_view)
                set_indstilling(conn, "program_from", p_from)
                set_indstilling(conn, "program_to", p_to)
                set_indstilling(conn, "program_height", p_height)

                s_bredde = get_indstilling(conn, "sidebar_bredde", 200)
                url_dele = [
                    f"id={p_id}",
                    f"columnWidth={s_bredde}",
                    f"height={p_height}",
                    "allowToChangeProgramView=false",
                    f"defaultProgramView={p_view}",
                    "buttonColor=1632a8",
                    "buttonIconColor=white",
                    "includeCollectiveTrack=true",
                ]
                if p_track:
                    url_dele.append(f"trackName={p_track}")
                if p_from:
                    url_dele.append(f"fromdate={p_from}")
                if p_to:
                    url_dele.append(f"todate={p_to}")

                fuld_url = "https://appadmin.purposeit.dk/program?" + "&".join(url_dele)
                set_indstilling(conn, "program_url", fuld_url)
                conn.commit()

            elif "vis_program" in request.form:

                val = "1" if request.form.get("vis_program") == "1" else "0"
                set_indstilling(conn, "vis_program", val)
                conn.commit()

            # ------------------------------------------------
            # RSS NYHEDER
            # ------------------------------------------------

            elif (
                "dr_interval_sekunder"
                in request.form
            ):

                try:

                    interval = int(
                        request.form[
                            "dr_interval_sekunder"
                        ]
                    )

                    antal = int(
                        request.form[
                            "dr_antal"
                        ]
                    )

                    rss_url = request.form.get(
                        "rss_url",
                        ""
                    ).strip()

                    rss_label = request.form.get(
                        "rss_label",
                        ""
                    ).strip()

                    if rss_url:
                        set_indstilling(
                            conn,
                            "rss_url",
                            rss_url
                        )

                    set_indstilling(
                        conn,
                        "rss_label",
                        rss_label
                    )

                    if 30 <= interval <= 3600:

                        set_indstilling(
                            conn,
                            "dr_interval_sekunder",
                            interval
                        )

                    if 1 <= antal <= 20:

                        set_indstilling(
                            conn,
                            "dr_antal",
                            antal
                        )

                    conn.commit()

                    reset_news_cache()

                except (
                    ValueError,
                    TypeError,
                    KeyError,
                ):
                    pass

            # ------------------------------------------------
            # VEJRBY
            # ------------------------------------------------

            elif "valgt_by" in request.form:

                by_navn = request.form[
                    "valgt_by"
                ]

                if by_navn in byer_koordinater:

                    set_indstilling(
                        conn,
                        "vejr_by",
                        by_navn
                    )

                    set_indstilling(
                        conn,
                        "vejr_lat",
                        byer_koordinater[
                            by_navn
                        ]["lat"]
                    )

                    set_indstilling(
                        conn,
                        "vejr_lon",
                        byer_koordinater[
                            by_navn
                        ]["lon"]
                    )

                    conn.commit()

            return redirect(
                url_for("admin.admin")
            )

        # ====================================================
        # HENT DATA TIL ADMIN
        # ====================================================

        alle_medier = conn.execute(
            """
            SELECT *
            FROM medier
            ORDER BY id ASC
            """
        ).fetchall()

        alle_nyheder = (
            hent_alle_nyheder_til_admin(
                conn
            )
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

        nuvaerende_by = (
            get_indstilling(
                conn,
                "vejr_by",
                VEJR_BY
            )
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

        vis_rss = (
            get_indstilling(
                conn,
                "vis_rss",
                "1"
            )
        )

        rss_url = (
            get_indstilling(
                conn,
                "rss_url",
                DR_RSS_URL
            )
        )

        rss_label = (
            get_indstilling(
                conn,
                "rss_label",
                "NYHEDER"
            )
        )

        program_id = (
            get_indstilling(
                conn,
                "program_id",
                "36"
            )
        )

        program_track = (
            get_indstilling(
                conn,
                "program_track",
                "Hovedprogram"
            )
        )

        program_view = (
            get_indstilling(
                conn,
                "program_view",
                "calendar"
            )
        )

        program_from = (
            get_indstilling(
                conn,
                "program_from",
                "1/7/2026"
            )
        )

        program_to = (
            get_indstilling(
                conn,
                "program_to",
                "30/7/2026"
            )
        )

        program_height = (
            get_indstilling(
                conn,
                "program_height",
                "700"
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

    # ========================================================
    # LAGERPLADS
    # ========================================================

    try:

        total, used, free = (
            shutil.disk_usage(
                BASE_DIR
            )
        )

        total_gb = (
            total / (1024 ** 3)
        )

        used_gb = (
            used / (1024 ** 3)
        )

        free_gb = (
            free / (1024 ** 3)
        )

        used_percent = (
            used / total * 100
        )

    except Exception:

        total_gb = 0
        used_gb = 0
        free_gb = 0
        used_percent = 0

    current_date = (
        datetime.now().strftime(
            "%Y-%m-%d"
        )
    )

    return render_template(
        "admin.html",

        medier=alle_medier,

        nyheder=alle_nyheder,

        nuvaerende_sekunder=(
            billed_sekunder
        ),

        nuvaerende_ticker_sekunder=(
            ticker_sekunder
        ),

        dr_interval_sekunder=(
            dr_interval_sekunder
        ),

        dr_antal=(
            dr_antal
        ),

        nuvaerende_by=(
            nuvaerende_by
        ),

        sidebar_bredde=(
            sidebar_bredde
        ),

        ticker_hoejde=(
            ticker_hoejde
        ),

        vis_ticker=(
            str(vis_ticker)
        ),

        vis_rss=(
            str(vis_rss)
        ),

        rss_url=(
            rss_url
        ),

        rss_label=(
            rss_label
        ),

        program_id=(
            program_id
        ),

        program_track=(
            program_track
        ),

        program_view=(
            program_view
        ),

        program_from=(
            program_from
        ),

        program_to=(
            program_to
        ),

        program_height=(
            program_height
        ),

        vis_program=(
            str(vis_program)
        ),

        byer=list(
            byer_koordinater.keys()
        ),

        current_date=(
            current_date
        ),

        disk_total_gb=(
            f"{total_gb:.1f}"
        ),

        disk_used_gb=(
            f"{used_gb:.1f}"
        ),

        disk_free_gb=(
            f"{free_gb:.1f}"
        ),

        disk_used_percent=round(
            used_percent,
            1
        ),
    )


# ============================================================
# SKIFT AKTIV / INAKTIV
# ============================================================

@admin_bp.route(
    "/skift-status/<int:id>",
    methods=["POST"]
)
def skift_status(id):

    if not session.get("logget_ind"):

        return jsonify(
            success=False,
            error="Ikke logget ind"
        ), 401

    data = request.get_json(
        silent=True
    )

    if not data:

        return jsonify(
            success=False,
            error="Ingen data modtaget"
        ), 400

    ny_status = (
        1
        if data.get("aktiv")
        else 0
    )

    conn = get_db_connection()

    try:

        medie = conn.execute(
            """
            SELECT
                id,
                udloebs_dato
            FROM medier
            WHERE id = ?
            """,
            (id,)
        ).fetchone()

        if not medie:

            return jsonify(
                success=False,
                error="Medie ikke fundet"
            ), 404

        if ny_status == 1:

            udloebs_dato = medie["udloebs_dato"]

            if udloebs_dato:

                if udloebs_dato < date.today().isoformat():

                    return jsonify(
                        success=False,
                        error="Mediet er udl\u00f8bet"
                    ), 400

        conn.execute(
            """
            UPDATE medier
            SET aktiv = ?
            WHERE id = ?
            """,
            (
                ny_status,
                id
            )
        )

        conn.commit()

    finally:

        conn.close()

    return jsonify(
        success=True
    )


# ============================================================
# AENDRE STARTDATO OG UDLOEBSDATO
# ============================================================

@admin_bp.route(
    "/aendre-datoer/<int:id>",
    methods=["POST"]
)
def aendre_datoer(id):

    if not session.get("logget_ind"):

        return redirect(
            url_for("auth.login")
        )

    start_dato = request.form.get(
        "start_dato",
        ""
    ).strip()

    udloebs_dato = request.form.get(
        "udloebs_dato",
        ""
    ).strip()

    def gyldig_dato(dato):

        if not dato:
            return True

        try:

            datetime.strptime(
                dato,
                "%Y-%m-%d"
            )

            return True

        except ValueError:

            return False

    if not gyldig_dato(start_dato):
        return redirect(
            url_for("admin.admin")
        )

    if not gyldig_dato(udloebs_dato):
        return redirect(
            url_for("admin.admin")
        )

    if (
        start_dato
        and udloebs_dato
        and start_dato > udloebs_dato
    ):

        return redirect(
            url_for("admin.admin")
        )

    conn = get_db_connection()

    try:

        if udloebs_dato:

            i_dag = (
                date.today().isoformat()
            )

            if udloebs_dato < i_dag:

                conn.execute(
                    """
                    UPDATE medier
                    SET
                        start_dato = ?,
                        udloebs_dato = ?,
                        aktiv = 0
                    WHERE id = ?
                    """,
                    (
                        start_dato or None,
                        udloebs_dato,
                        id
                    )
                )

            else:

                conn.execute(
                    """
                    UPDATE medier
                    SET
                        start_dato = ?,
                        udloebs_dato = ?
                    WHERE id = ?
                    """,
                    (
                        start_dato or None,
                        udloebs_dato,
                        id
                    )
                )

        else:

            conn.execute(
                """
                UPDATE medier
                SET
                    start_dato = ?,
                    udloebs_dato = NULL
                WHERE id = ?
                """,
                (
                    start_dato or None,
                    id
                )
            )

        conn.commit()

    finally:

        conn.close()

    return redirect(
        url_for("admin.admin")
    )


# ============================================================
# SLET MEDIE
# ============================================================

@admin_bp.route(
    "/slet/<int:id>"
)
def slet(id):

    if not session.get("logget_ind"):

        return redirect(
            url_for("auth.login")
        )

    conn = get_db_connection()

    try:

        medie = conn.execute(
            """
            SELECT filnavn
            FROM medier
            WHERE id = ?
            """,
            (id,)
        ).fetchone()

        if medie:

            filsti = os.path.join(
                current_app.config[
                    "UPLOAD_FOLDER"
                ],
                medie["filnavn"]
            )

            try:

                os.remove(filsti)

            except FileNotFoundError:

                pass

            conn.execute(
                """
                DELETE FROM medier
                WHERE id = ?
                """,
                (id,)
            )

            conn.commit()

    finally:

        conn.close()

    return redirect(
        url_for("admin.admin")
    )


# ============================================================
# SLET LOKAL NYHED
# ============================================================

@admin_bp.route(
    "/slet-nyhed/<int:id>"
)
def slet_nyhed(id):

    if not session.get("logget_ind"):

        return redirect(
            url_for("auth.login")
        )

    conn = get_db_connection()

    try:

        conn.execute(
            """
            DELETE FROM ticker
            WHERE id = ?
            """,
            (id,)
        )

        conn.commit()

    finally:

        conn.close()

    return redirect(
        url_for("admin.admin")
    )


# ============================================================
# VIS UPLOADET FIL
# ============================================================

@admin_bp.route(
    "/uploads/<path:filename>"
)
def uploaded_file(filename):

    return send_from_directory(
        current_app.config[
            "UPLOAD_FOLDER"
        ],
        filename
    )


# ============================================================
# TILLAD REBOOT FRA ADMINSIDE
# ============================================================

@admin_bp.route(
    "/reboot-system",
    methods=["POST"]
)
def reboot_system():

    if not session.get("logget_ind"):
        return redirect(
            url_for("auth.login")
        )

    session.clear()

    login_url = url_for("auth.login")

    subprocess.Popen(
        ["sudo", "reboot"]
    )

    return f"""
    <!DOCTYPE html>
    <html lang="da">
    <head>
        <meta charset="UTF-8">
        <title>Genstarter...</title>
    </head>
    <body style="font-family: Arial, sans-serif; text-align: center; padding-top: 80px; background: #f4f5f9; color: #222;">
        <h2>&#128260; Raspberry Pi genstarter nu...</h2>
        <p>Du bliver automatisk sendt tilbage til login om <span id="sek">40</span> sekunder.</p>

        <script>
            let sek = 40;
            const el = document.getElementById("sek");
            setInterval(() => {{
                sek--;
                if (sek >= 0) el.textContent = sek;
            }}, 1000);

            setTimeout(() => {{
                window.location.href = "{login_url}";
            }}, 40000);
        </script>
    </body>
    </html>
    """
