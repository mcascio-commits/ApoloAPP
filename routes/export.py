from flask import Blueprint, render_template, send_file, request
from flask_login import login_required
from models import Placement, Plage, Salle, Groupe, Professeur
from functools import wraps
import io

export_bp = Blueprint('export', __name__)

JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi']


@export_bp.route('/')
@login_required
def index():
    return render_template('export/index.html')


@export_bp.route('/excel')
@login_required
def excel():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    wb = Workbook()
    ws = wb.active
    ws.title = 'Horaire'

    plages = Plage.query.order_by(Plage.numero).all()
    placements = Placement.query.all()

    # Index placements par (jour, plage_id)
    grid = {}
    for p in placements:
        grid.setdefault((p.jour, p.plage_id), []).append(p)

    # En-têtes
    header_fill = PatternFill(start_color='185FA5', end_color='185FA5', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    border = Border(*[Side(style='thin', color='DDDDDD')] * 4)
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)

    ws.cell(row=1, column=1, value='Plage').fill = header_fill
    ws.cell(row=1, column=1).font = header_font
    for j, jour in enumerate(JOURS):
        c = ws.cell(row=1, column=j + 2, value=jour.capitalize())
        c.fill = header_fill
        c.font = header_font
        c.alignment = center

    for i, plage in enumerate(plages):
        r = i + 2
        c = ws.cell(row=r, column=1, value=plage.label_complet)
        c.font = Font(bold=True)
        c.alignment = center
        for j, jour in enumerate(JOURS):
            items = grid.get((jour, plage.id), [])
            txt = '\n'.join(
                f"{(pl.groupe.nom if pl.groupe else '?')} · {(pl.professeur.nom_complet if pl.professeur else '')} · {(pl.salle.nom if pl.salle else '')}"
                for pl in items
            )
            cell = ws.cell(row=r, column=j + 2, value=txt)
            cell.alignment = center
            cell.border = border

    ws.column_dimensions['A'].width = 20
    for col in 'BCDEF':
        ws.column_dimensions[col].width = 28

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name='horaire_apollo.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
