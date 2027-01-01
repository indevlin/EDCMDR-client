"""The Squad Goals window, from the tray menu.

    Events        each verified commander's squadron events and those they were invited to, with standings
    Run an event  shown when that commander is the squadron's verified leader: make, change, end, finalize or
                  cancel an event, invite, remove a member, and the squadron's Discord webhook

Every call to the server runs off the window's thread; its answer, or why it failed, shows in the line under
the buttons.
"""
import html
import threading
import time
from datetime import datetime, timezone

from PySide6.QtCore import QDate, QObject, QRect, QSize, QStringListModel, Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QCompleter, QDateEdit, QDialog,
                               QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from edcmdr_core.publisher import journal_line

from .. import squad as S

REFRESH_MS = 3000

BETA = 'BETA · feedback: discord.indevlin.com'
HELP_POOL = 'The credits you will pay out. Leave blank for an event with standings only.'
HELP_TIERS = ("Optional. Unlock the pool in steps as the squadron's combined total grows, top tier first: for "
              'example all of the pool at 25,000 t, then 50% of it at 10,000 t. Rows may be entered in any order; '
              'they are kept highest first. With no tiers the whole pool is paid.')
HELP_PLACES = ('How many shares the top places get, in order: "50, 30, 20" pays 1st place 50 shares, 2nd 30 and '
               '3rd 20. Each place can get the same as the place above it or less, never more. Leave blank to '
               'share the pool by amount: whoever brings in twice as much gets twice as much.')
HELP_BANDS = ('Optional. Shares for everyone after the top places, in groups: "the next 50% of them get 5 shares '
              'each, the rest 2". A group never gets more than a place above it.')
HELP_FLOOR = ('The least a commander must bring in to share in the prize at all. Everyone still shows in the '
              'standings.')
HELP_WHERE = ('Optional: count only what happens in one star system (its name, or its number if you know it), at '
              'one station, outpost, settlement or carrier in it{}. Leave a field blank for anywhere{}.')
HELP_AUTO = ('ED Commanders posts to the webhook by itself, whether or not you are online: when you save the '
             'event, when it starts, while it runs (every 6 hours for a one-day event, every 12 for two days, '
             'daily for longer), when it ends, and the final results with rewards.')
EVENTS_CSS = """
h3 { color: #ff7a1a; margin: 14px 0 4px 0; }
.dim { color: #8a7a62; }
td.k { color: #8a7a62; padding-right: 14px; }
table.st { margin-top: 6px; }
table.st th { color: #ff7a1a; text-align: left; padding: 2px 10px 2px 0; }
table.st td { padding: 2px 10px 2px 0; }
tr.me td { color: #ff7a1a; font-weight: bold; }
"""

W_SHORT, W_DATE, W_MID, W_WIDE = 170, 190, 300, 460


class _Bridge(QObject):
    done = Signal(object, object, object)       # callback, result, error


class _ListCompleter(QCompleter):
    """Suggests for the name being typed after the last comma, and keeps the ones before it."""

    def splitPath(self, path: str) -> list[str]:
        return [path.split(',')[-1].strip()]

    def pathFromIndex(self, index) -> str:
        text = self.widget().text()
        done = text.rsplit(',', 1)[0] if ',' in text else ''
        item = super().pathFromIndex(index)
        return f'{done}, {item}' if done else item


def _qdate(ts: int) -> QDate:
    t = datetime.fromtimestamp(int(ts), timezone.utc)
    return QDate(t.year, t.month, t.day)


def _today() -> QDate:
    t = datetime.now(timezone.utc)
    return QDate(t.year, t.month, t.day)


def _day(d: QDate) -> int:
    return S.utc_day(d.year(), d.month(), d.day())


def _sized(w, width: int):
    w.setFixedWidth(width)
    return w


class _Wrapped(QLabel):
    """Wrapped text at a set width, its height measured in the font it is drawn in."""

    def __init__(self, text: str = '', width: int = W_WIDE) -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setFixedWidth(width)

    def _height(self) -> int:
        if not self.text():
            return 0
        self.ensurePolished()
        m = self.contentsMargins()
        w = self.width() - m.left() - m.right()
        r = self.fontMetrics().boundingRect(QRect(0, 0, w, 100000), int(Qt.TextWordWrap), self.text())
        return r.height() + m.top() + m.bottom() + 2

    def minimumSizeHint(self):
        return QSize(self.width(), self._height())

    def sizeHint(self):
        return self.minimumSizeHint()

    def setText(self, text: str) -> None:
        super().setText(text)
        self.updateGeometry()


def _hint(text: str) -> QLabel:
    lab = _Wrapped(text)
    lab.setObjectName('note')
    return lab


def _group(title: str):
    box = QGroupBox(title)
    form = QFormLayout(box)
    form.setFieldGrowthPolicy(QFormLayout.FieldsStayAtSizeHint)
    form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
    form.setHorizontalSpacing(14)
    form.setVerticalSpacing(8)
    return box, form


class _Table(QWidget):
    """Rows of two numbers with Add and Remove: tiers and bands. It grows with its rows."""

    def __init__(self, heads: tuple[str, str], changed) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.t = QTableWidget(0, 2)
        self.t.setHorizontalHeaderLabels(list(heads))
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.verticalHeader().setVisible(False)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.t.itemChanged.connect(lambda *_: changed())
        self.t.model().rowsInserted.connect(lambda *_: self._fit())
        self.t.model().rowsRemoved.connect(lambda *_: self._fit())
        row = QHBoxLayout()
        add, rem = QPushButton('Add row'), QPushButton('Remove row')
        add.clicked.connect(lambda: (self._add(), changed()))
        rem.clicked.connect(lambda: (self.t.removeRow(self.t.currentRow() if self.t.currentRow() >= 0
                                                      else self.t.rowCount() - 1), changed()))
        row.addWidget(add)
        row.addWidget(rem)
        row.addStretch(1)
        lay.addWidget(self.t)
        lay.addLayout(row)
        self._fit()

    def _add(self) -> None:
        r = self.t.rowCount()
        self.t.insertRow(r)
        it = QTableWidgetItem('')
        self.t.setItem(r, 0, it)
        self.t.setCurrentCell(r, 0)
        self.t.editItem(it)

    def _fit(self) -> None:
        n = self.t.rowCount()
        body = sum(self.t.rowHeight(r) for r in range(n)) if n else self.t.verticalHeader().defaultSectionSize()
        self.t.setFixedHeight(self.t.horizontalHeader().sizeHint().height() + body + 2 * self.t.frameWidth())
        self.updateGeometry()
        QTimer.singleShot(0, self._relayout)

    def _relayout(self) -> None:
        """Re-runs every enclosing layout, so what is below moves down with the table."""
        w = self
        while w is not None:
            if w.layout() is not None:
                w.layout().invalidate()
                w.layout().activate()
            w = w.parentWidget()

    def rows(self) -> list[tuple[str, str]]:
        out = []
        for r in range(self.t.rowCount()):
            a, b = (self.t.item(r, c) for c in (0, 1))
            a, b = (a.text().strip() if a else ''), (b.text().strip() if b else '')
            if a or b:
                out.append((a, b))
        return out

    def set_rows(self, rows: list[tuple]) -> None:
        self.t.blockSignals(True)
        self.t.setRowCount(0)
        for a, b in rows:
            r = self.t.rowCount()
            self.t.insertRow(r)
            self.t.setItem(r, 0, QTableWidgetItem(str(a)))
            self.t.setItem(r, 1, QTableWidgetItem(str(b)))
        self.t.blockSignals(False)
        self._fit()


class _InviteDialog(QDialog):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.setWindowTitle('Make an invitation')
        f = QFormLayout(self)
        self.kind = QComboBox()
        self.kind.addItem('Anyone verified who has the code', 'general')
        self.kind.addItem('One commander', 'personal')
        self.name = QLineEdit()
        self.name.setPlaceholderText('Commander name, for an invitation for one commander')
        self.days = QSpinBox()
        self.days.setRange(0, 62)
        self.days.setSpecialValueText('When the event ends')
        self.uses = QSpinBox()
        self.uses.setRange(0, 10000)
        self.uses.setSpecialValueText('No limit')
        f.addRow('For', self.kind)
        f.addRow('Commander', self.name)
        f.addRow('Expires after (days)', self.days)
        f.addRow('Uses', self.uses)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def body(self) -> dict:
        b: dict = {'kind': self.kind.currentData()}
        if b['kind'] == 'personal':
            b['name'] = self.name.text().strip()
        if self.days.value():
            b['expires'] = int(time.time() + self.days.value() * 86400)
        if self.uses.value() and b['kind'] == 'general':
            b['max_uses'] = self.uses.value()
        return b


class LeaderForm(QWidget):
    """Run an event: the squadron leader's form."""

    def __init__(self, win: 'SquadWindow') -> None:
        super().__init__()
        self.win = win
        self.eid: str | None = None
        self.events: dict = {}
        self.stations_for = ''
        self.want_market: int | None = None
        self.station_names: dict = {}
        self.names_for: str | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 6, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        page = QWidget()
        scroll.setWidget(page)
        outer.addWidget(scroll, 1)
        self._scroll = scroll
        top = QVBoxLayout(page)
        top.setContentsMargins(4, 0, 4, 0)
        top.setSpacing(12)

        box, f = _group('The event')
        self.pick = _sized(QComboBox(), W_MID)
        self.pick.currentIndexChanged.connect(self._picked)
        f.addRow('Event', self.pick)
        self.title = _sized(QLineEdit(), W_MID)
        self.title.setMaxLength(64)
        self.title.setPlaceholderText('Osmium Rush')
        f.addRow('Title', self.title)
        self.note = _sized(QLineEdit(), W_WIDE)
        self.note.setMaxLength(280)
        self.note.setPlaceholderText('Optional: a line for your squadron')
        f.addRow('Note', self.note)
        top.addWidget(box)

        box, f = _group('When (UTC, whole days)')
        self.starts, self.ends = QDateEdit(), QDateEdit()
        for d in (self.starts, self.ends):
            d.setCalendarPopup(True)
            d.setDisplayFormat('ddd d MMM yyyy')
            d.setDate(_today())
            d.setFixedWidth(W_DATE)
        self.starts.dateChanged.connect(self._dates)
        self.ends.dateChanged.connect(self._dates)
        f.addRow('First day', self.starts)
        f.addRow('Last day', self.ends)
        self.days = _hint('')
        f.addRow('', self.days)
        top.addWidget(box)

        box, f = _group('What counts')
        self.measure = _sized(QComboBox(), W_MID)
        for activity, keys in S.ACTIVITIES.items():
            if self.measure.count():
                self.measure.insertSeparator(self.measure.count())
            self.measure.addItem(activity)
            head = self.measure.model().item(self.measure.count() - 1)
            head.setEnabled(False)
            font = head.font()
            font.setBold(True)
            head.setFont(font)
            for key in keys:
                self.measure.addItem(S.METRICS[key][0], key)
        self.measure.setCurrentIndex(self.measure.findData('mined_tons'))
        self.measure.currentIndexChanged.connect(self._units)
        f.addRow('Measure', self.measure)
        srow = QHBoxLayout()
        self.system = _sized(QLineEdit(), W_MID)
        self.system.setPlaceholderText('Anywhere, or a system such as Ogmar')
        self.system.editingFinished.connect(self._find)
        find = QPushButton('Find')
        find.clicked.connect(self._find)
        srow.addWidget(self.system)
        srow.addWidget(find)
        srow.addStretch(1)
        f.addRow('Star system', srow)
        self.found = _hint('')
        f.addRow('', self.found)
        self.station = _sized(QComboBox(), W_WIDE)
        self.station.addItem('Anywhere in the system', None)
        f.addRow('Station', self.station)
        self.commodities = _sized(QLineEdit(), W_WIDE)
        self.commodities.setPlaceholderText('Anything, or names such as Osmium, Low Temperature Diamonds')
        self.commodities.editingFinished.connect(self._check_commodities)
        self.completer = _ListCompleter([], self.commodities)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.commodities.setCompleter(self.completer)
        f.addRow('Commodities', self.commodities)
        self.commodity_note = _hint('')
        f.addRow('', self.commodity_note)
        self.factions = _sized(QLineEdit(), W_WIDE)
        self.factions.setPlaceholderText('Any faction, or names such as Ogmar Front, Sol Party')
        f.addRow('Factions', self.factions)
        self.factions.setToolTip('The faction paying the bounty or bond, or giving the mission. Exact names, '
                                 'comma between them; capitals do not matter.')
        self.power = _sized(QComboBox(), W_MID)
        self.power.addItem('Any power', None)
        for pw in S.POWERS:
            self.power.addItem(pw, pw)
        f.addRow('Power', self.power)
        self.where_form = f
        top.addWidget(box)

        box, f = _group('Prize')
        self.pool = _sized(QLineEdit(), W_SHORT)
        self.pool.setPlaceholderText('100M')
        self.pool.textChanged.connect(self._preview)
        self.pool.setToolTip(HELP_POOL)
        f.addRow('Prize pool (credits)', self.pool)
        self.tiers = _Table(('Squadron total reaches', 'Share of the pool paid (%)'), self._preview)
        self.tiers.setFixedWidth(W_WIDE)
        self.tiers.setToolTip(HELP_TIERS)
        f.addRow('Reward tiers', self.tiers)
        self.places = _sized(QLineEdit(), W_MID)
        self.places.setPlaceholderText('50, 30, 20')
        self.places.textChanged.connect(self._preview)
        self.places.setToolTip(HELP_PLACES)
        f.addRow('Shares for the top places', self.places)
        self.bands = _Table(('The next … % of the rest', 'Shares each'), self._preview)
        self.bands.setFixedWidth(W_WIDE)
        self.bands.setToolTip(HELP_BANDS)
        f.addRow('Shares for everyone else', self.bands)
        self.floor = _sized(QLineEdit(), W_SHORT)
        self.floor.setPlaceholderText('0')
        self.floor.textChanged.connect(self._preview)
        self.floor_label = QLabel('Participation floor')
        self.floor.setToolTip(HELP_FLOOR)
        f.addRow(self.floor_label, self.floor)
        self.preview = _Wrapped('')
        self.preview.setObjectName('head')
        f.addRow('Example', self.preview)
        top.addWidget(box)

        box, f = _group('Discord')
        self.auto = QCheckBox('Post to Discord automatically')
        self.auto.setToolTip(HELP_AUTO)
        f.addRow('Announcements', self.auto)
        hook = QHBoxLayout()
        self.hook = _sized(QLineEdit(), W_WIDE)
        self.hook.setPlaceholderText('https://discord.com/api/webhooks/…')
        hs, hf, ha = QPushButton('Save'), QPushButton('Forget'), QPushButton('Announce now')
        hs.setToolTip('Saved for your squadron and used for every event until you forget it.')
        hf.setToolTip("Forget the squadron's webhook.")
        ha.setToolTip('Post the event to Discord as it stands now.')
        hs.clicked.connect(self._hook_save)
        hf.clicked.connect(self._hook_forget)
        ha.clicked.connect(lambda: self._act('announce', 'Posted to Discord.'))
        hook.addWidget(self.hook)
        for b in (hs, hf, ha):
            hook.addWidget(b)
        hook.addStretch(1)
        f.addRow('Webhook', hook)
        top.addWidget(box)

        box, f = _group('Members')
        member = QHBoxLayout()
        self.member = _sized(QLineEdit(), W_MID)
        self.member.setPlaceholderText('Commander name')
        rm, rs = QPushButton('Remove from events'), QPushButton('Restore')
        rm.clicked.connect(lambda: self._member('remove'))
        rs.clicked.connect(lambda: self._member('restore'))
        member.addWidget(self.member)
        member.addWidget(rm)
        member.addWidget(rs)
        member.addStretch(1)
        f.addRow('Member', member)
        top.addWidget(box)
        top.addStretch(1)

        # The actions, always in view under the form.
        bar = QHBoxLayout()
        self.b_save = QPushButton('Save event')
        self.b_end = QPushButton('End now')
        self.b_final = QPushButton('Finalize results')
        self.b_cancel = QPushButton('Cancel event')
        self.b_invite = QPushButton('Make invitation…')
        self.b_final.setToolTip('After the event ends, make the results final now instead of waiting the 24 hours '
                                'late journal days are read for.')
        self.b_save.clicked.connect(self._save)
        self.b_end.clicked.connect(lambda: self._act('close', 'Ended now. Late journal days are read for 24 hours, '
                                                     'then the results are final.'))
        self.b_final.clicked.connect(lambda: self._act('finalize', 'The results are final.'))
        self.b_cancel.clicked.connect(lambda: self._act('cancel', 'Cancelled.'))
        self.b_invite.clicked.connect(self._invite)
        for b in (self.b_save, self.b_end, self.b_final, self.b_cancel, self.b_invite):
            bar.addWidget(b)
        bar.addStretch(1)
        outer.addLayout(bar)
        self.status = QLabel('')
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        outer.addWidget(self.status)
        self._units()
        self._dates()
        self.fill([])

    # ── helpers ─────────────────────────────────────────────────────────────
    def say(self, text: str, bad: bool = False) -> None:
        self.status.setText(f"<span style='color:#e05c5c'>{text}</span>" if bad else text)

    def _unit(self) -> str:
        return S.METRICS.get(self.measure.currentData(), ('', 't', None))[1]

    def _has_commodities(self) -> bool:
        return self.measure.currentData() in S.COMMODITY_METRICS

    def _units(self) -> None:
        key = self.measure.currentData()
        own = S.METRICS.get(key, ('', '', None))[2]
        for w in (self.commodities, self.commodity_note):
            self.where_form.setRowVisible(w, self._has_commodities())
        self.where_form.setRowVisible(self.factions, key in S.FACTION_METRICS)
        self.where_form.setRowVisible(self.power, own == 'power')
        extra = {'commodity': (', and only for the commodities you name', ' or anything'),
                 'faction': (', and only for the factions you name', ' or any faction'),
                 'power': (', and only for one power', ' or any power')}.get(own, ('', ''))
        self.system.setToolTip(HELP_WHERE.format(*extra))
        u = {'cr': 'credits', 't': 'tons'}.get(self._unit(), self._unit())
        self.floor_label.setText(f'Participation floor ({u})')
        self.tiers.t.setHorizontalHeaderLabels([f'Squadron total reaches ({u})', 'Share of the pool paid (%)'])
        self._preview()

    def _dates(self) -> None:
        self.ends.setMinimumDate(self.starts.date())
        self.ends.setMaximumDate(self.starts.date().addDays(61))
        if self.eid is None:
            self.starts.setMinimumDate(_today().addDays(-14))
        n = self.starts.date().daysTo(self.ends.date()) + 1
        self.days.setText(f"{n} day{'s' if n != 1 else ''}: from 00:00:00 UTC on the first to 23:59:59 UTC on "
                          f"the last.")

    def payout(self) -> dict:
        return S.payout_of(self.pool.text(), self.tiers.rows(), self.places.text(), self.bands.rows(),
                           self.floor.text())

    def _preview(self) -> None:
        try:
            self.preview.setText(S.preview(self.payout()))
        except (ValueError, TypeError):
            self.preview.setText('…')

    # ── events in the picker ────────────────────────────────────────────────
    def reset(self) -> None:
        """Another commander: start from a new event."""
        self.events = {}
        self.pick.blockSignals(True)
        self.pick.clear()
        self.pick.blockSignals(False)
        self.eid = None
        self.fill([])
        self._picked()

    def fill(self, events: list) -> None:
        mine = [e for e in events if e.get('leader') and e.get('state') in S.LIVE]
        ids = [None] + [e['id'] for e in mine]
        have = [self.pick.itemData(i) for i in range(self.pick.count())]
        self.events = {e['id']: e for e in mine}
        if ids != have:
            cur = self.eid
            self.pick.blockSignals(True)
            self.pick.clear()
            self.pick.addItem('New event', None)
            for e in mine:
                self.pick.addItem(f"{e['title']} ({e['state']})", e['id'])
            i = self.pick.findData(cur)
            self.pick.setCurrentIndex(i if i >= 0 else 0)
            self.pick.blockSignals(False)
            if i < 0 and cur is not None:
                self._picked()
        self._buttons()

    def _picked(self) -> None:
        self.eid = self.pick.currentData()
        ev = self.events.get(self.eid) if self.eid else None
        if ev is None:
            self.eid = None
            for w in (self.title, self.note, self.pool, self.places, self.floor, self.system, self.commodities,
                      self.factions):
                w.clear()
            self.power.setCurrentIndex(0)
            self.tiers.set_rows([])
            self.bands.set_rows([])
            self.starts.setDate(_today())
            self.ends.setDate(_today())
            self.auto.setChecked(False)
            self._stations([], None)
            self.found.setText('')
            self.stations_for = ''
        else:
            self.title.setText(ev.get('title') or '')
            self.note.setText(ev.get('note') or '')
            self.starts.setMinimumDate(_qdate(ev['starts']).addDays(-14))
            self.starts.setDate(_qdate(ev['starts']))
            self.ends.setDate(_qdate(ev['ends']))
            self.measure.setCurrentIndex(max(0, self.measure.findData(ev.get('metric'))))
            p = ev.get('payout') or {}
            self.pool.setText(f"{int(p.get('pool') or 0):,}" if p.get('pool') else '')
            self.places.setText(', '.join(f'{x:g}' for x in p.get('places') or []))
            self.bands.set_rows([(f"{b['pct']:g}", f"{b['w']:g}") for b in p.get('bands') or []])
            self.tiers.set_rows([(f"{int(t['target']):,}", str(int(t['pct'])))
                                 for t in sorted(p.get('tiers') or [], key=lambda t: -int(t['target']))])
            self.floor.setText(f"{int(p.get('min') or 0):,}" if p.get('min') else '')
            f = ev.get('filters') or {}
            sysn = (f.get('systems') or [{}])[0].get('name', '')
            self.system.setText(sysn)
            self.commodities.setText(', '.join(f.get('commodity_names') or f.get('commodities') or []))
            self.factions.setText(', '.join(f.get('factions') or []))
            self.power.setCurrentIndex(max(0, self.power.findData(f.get('power'))))
            self.auto.setChecked(bool(ev.get('auto_announce')))
            markets = f.get('markets') or []
            self.want_market = markets[0] if markets else None
            self.stations_for = ''
            if sysn:
                self._find()
        self._dates()
        self._buttons()
        self._preview()

    def _buttons(self) -> None:
        ev = self.events.get(self.eid) if self.eid else None
        st = ev.get('state') if ev else None
        self.b_save.setText('Save changes' if ev else 'Save event')
        self.b_end.setEnabled(st in ('upcoming', 'open'))
        self.b_final.setEnabled(st in ('settling', 'closing'))
        self.b_cancel.setEnabled(ev is not None)
        self.b_invite.setEnabled(st in ('upcoming', 'open'))

    def load_names(self) -> None:
        """Every commodity name, once per commander, for the suggestions."""
        fid = self.win.fid()
        if not fid or self.names_for == fid:
            return
        self.names_for = fid

        def done(j, err):
            if err is None:
                self.completer.setModel(QStringListModel(j.get('all_commodities') or [], self.completer))
            else:
                self.names_for = None
        self.win.call(lambda: self.win.admin('lookup', list=True), done)

    def set_webhook(self, saved: bool) -> None:
        self.hook.setPlaceholderText('A webhook is saved for your squadron (hidden). Forget it, or paste a new one.'
                                     if saved else 'https://discord.com/api/webhooks/…')

    # ── system, station, commodities ────────────────────────────────────────
    def _stations(self, stations: list, want) -> None:
        self.station.clear()
        self.station.addItem('Anywhere in the system', None)
        self.station_names = {s['market_id']: s['name'] for s in stations}
        for s in stations:
            kind = f" ({s['type']})" if s.get('type') else ''
            self.station.addItem(f"{s['name']}{kind}", s['market_id'])
        i = self.station.findData(want) if want is not None else 0
        self.station.setCurrentIndex(i if i >= 0 else 0)

    def _find(self) -> None:
        text = self.system.text().strip()
        if not text:
            self.found.setText('')
            self._stations([], None)
            self.stations_for = ''
            return
        if text == self.stations_for:
            return
        self.stations_for = text
        self.found.setText('Looking it up…')
        want = self.want_market if self.want_market is not None else self.station.currentData()

        def done(j, err):
            if err is not None:
                self.found.setText(str(err))
                return
            if not j.get('system'):
                self.found.setText(f'No known star system is called {text}. Check the spelling.')
                self._stations([], None)
                return
            sy = j['system']
            self.system.setText(sy['name'])
            self.stations_for = sy['name']
            n = len(j.get('stations') or [])
            self.found.setText(f"{sy['name']} (system address {sy['id64']}): {n} place{'s' if n != 1 else ''} "
                               f"with a market." if n else f"{sy['name']} (system address {sy['id64']}).")
            self._stations(j.get('stations') or [], want)
            self.want_market = None
        self.win.call(lambda: self.win.admin('lookup', system=text), done)

    def _check_commodities(self, then=None) -> None:
        typed = [x.strip() for x in self.commodities.text().split(',') if x.strip()]
        if not typed or not self._has_commodities():
            self.commodity_note.setText('')
            if then:
                then([])
            return

        def done(j, err):
            if err is not None:
                self.commodity_note.setText(str(err))
                if then:
                    self.say(f'Could not check the commodities: {err}', True)
                return
            names, bad = [], []
            for c in j.get('commodities') or []:
                if c.get('symbol'):
                    names.append(c['name'])
                else:
                    sug = c.get('suggest') or []
                    bad.append(f"{c['typed']}" + (f" (did you mean {', '.join(sug)}?)" if sug else ''))
            if bad:
                self.commodity_note.setText('Not found: ' + '; '.join(bad))
                if then:
                    self.say('Not saved: fix the commodities first.', True)
                return
            self.commodities.setText(', '.join(names))
            self.commodity_note.setText('')
            if then:
                then(names)
        self.win.call(lambda: self.win.admin('lookup', commodities=typed), done)

    # ── actions ─────────────────────────────────────────────────────────────
    def body(self, commodities: list) -> dict:
        title = self.title.text().strip()
        if not title:
            raise ValueError('Give the event a title.')
        key = self.measure.currentData()
        market = self.station.currentData()
        system = self.system.text().strip()
        b = {'title': title, 'note': self.note.text().strip() or None, 'metric': key,
             'starts': _day(self.starts.date()), 'ends': _day(self.ends.date()) + 86399,
             'filters': {'systems': [system] if system else [],
                         'markets': [market] if market else [],
                         'market_names': {str(market): self.station_names.get(market, '')} if market else {},
                         'commodities': commodities,
                         'factions': [x.strip() for x in self.factions.text().split(',') if x.strip()]
                         if key in S.FACTION_METRICS else [],
                         'power': self.power.currentData() if S.METRICS.get(key, ('', '', None))[2] == 'power'
                         else None},
             'payout': self.payout(), 'auto_announce': self.auto.isChecked()}
        if self.eid:
            b['id'] = self.eid
        return b

    def _save(self) -> None:
        def go(names):
            try:
                body = self.body(names)
            except ValueError as e:
                self.say(str(e), True)
                return

            def done(j, err):
                if err is not None:
                    self.say(str(err), True)
                    return
                ev = j.get('event') or {}
                self.eid = ev.get('id')
                self.events[self.eid] = ev
                self.say(f"Saved {ev.get('title')}. Your squadron sees it now.")
                self.win.refresh(force=True)
            self.say('Saving…')
            self.win.call(lambda: self.win.admin('save', **body), done)
        self._check_commodities(then=go)

    def _act(self, action: str, ok: str) -> None:
        if not self.eid:
            self.say('Choose the event first.', True)
            return
        eid = self.eid

        def done(j, err):
            self.say(str(err), True) if err is not None else self.say(ok)
            self.win.refresh(force=True)
        self.win.call(lambda: self.win.admin(action, id=eid), done)

    def _invite(self) -> None:
        dlg = _InviteDialog(self)
        if not dlg.exec():
            return
        body = dict(dlg.body(), id=self.eid)

        def done(j, err):
            if err is not None:
                self.say(str(err), True)
                return
            who = f"CMDR {j['for']} only" if j.get('for') else 'anyone verified who has it'
            self.say(f"Invitation code <b>{j['code']}</b> ({who}). They enter it under Squad Goals › Use "
                     f"invitation in the EDCMDR client, or in EDLD.")
        self.win.call(lambda: self.win.admin('invite', **body), done)

    def _member(self, action: str) -> None:
        name = self.member.text().strip()
        if not name:
            self.say("Type the member's commander name.", True)
            return

        def done(j, err):
            if err is not None:
                self.say(str(err), True)
            elif action == 'remove':
                self.say(f"CMDR {j.get('removed')} no longer counts in your squadron's events.")
            else:
                self.say(f"CMDR {j.get('restored')} counts in your squadron's events again.")
        self.win.call(lambda: self.win.admin(action, name=name), done)

    def _hook_save(self) -> None:
        url = self.hook.text().strip()
        if not url:
            self.say('Paste the webhook address from Discord (Server Settings › Integrations › Webhooks).', True)
            return

        def done(j, err):
            if err is not None:
                self.say(str(err), True)
                return
            self.hook.clear()
            self.set_webhook(True)
            self.say('Webhook saved for your squadron' + (', and a test message posted.' if j.get('tested')
                                                         else ', but the test message did not go: check it.'))
        self.win.call(lambda: self.win.admin('webhook', url=url, test=True), done)

    def _hook_forget(self) -> None:
        def done(j, err):
            if err is not None:
                self.say(str(err), True)
                return
            self.hook.clear()
            self.set_webhook(False)
            self.say('Webhook forgotten.')
        self.win.call(lambda: self.win.admin('forget-webhook'), done)


class SquadWindow(QWidget):
    """Squad Goals for the commander chosen at the top."""

    def __init__(self, engine) -> None:
        super().__init__()
        self.engine = engine
        self.setWindowTitle('EDCMDR · Squad Goals')
        self.resize(900, 760)
        self._bridge = _Bridge()
        self._bridge.done.connect(lambda cb, res, err: cb(res, err))
        lay = QVBoxLayout(self)
        beta = QLabel(BETA)
        beta.setWordWrap(True)
        beta.setObjectName('note')
        lay.addWidget(beta)
        row = QHBoxLayout()
        row.addWidget(QLabel('Commander'))
        self.who = QComboBox()
        self.who.setMinimumWidth(260)
        self.who.currentIndexChanged.connect(self._who_changed)
        row.addWidget(self.who)
        row.addStretch(1)
        lay.addLayout(row)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)

        ev = QWidget()
        el = QVBoxLayout(ev)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.document().setDefaultStyleSheet(EVENTS_CSS)
        el.addWidget(self.view, 1)
        brow = QHBoxLayout()
        self.join_btn, self.sync_btn = QPushButton('Use invitation…'), QPushButton('Update standings')
        self.sync_btn.setToolTip('Read your events, and your journal from Frontier, now (at most every 30 '
                                 'minutes: Frontier writes its copy of the journal with a delay).')
        self.join_btn.clicked.connect(self._join)
        self.sync_btn.clicked.connect(self._sync)
        self.ev_status = QLabel('')
        self.ev_status.setWordWrap(True)
        brow.addWidget(self.join_btn)
        brow.addWidget(self.sync_btn)
        brow.addWidget(self.ev_status, 1)
        el.addLayout(brow)
        self.tabs.addTab(ev, 'Events')
        self.form = LeaderForm(self)
        self.tabs.addTab(self.form, 'Run an event')
        self.tabs.setTabVisible(1, False)
        self._html = ''
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_MS)
        self.refresh(force=True)

    # ── calls ───────────────────────────────────────────────────────────────
    def fid(self) -> str | None:
        return self.who.currentData()

    def admin(self, action: str, **body) -> dict:
        return self.engine.event_admin(self.fid(), action, **body)

    def call(self, fn, cb) -> None:
        """fn() off this thread; cb(result, error) back on it."""
        def run():
            try:
                res, err = fn(), None
            except Exception as e:              # the server's refusals are written for the player
                res, err = None, e
            self._bridge.done.emit(cb, res, err)
        threading.Thread(target=run, daemon=True, name='squad-goals-call').start()

    # ── what shows ──────────────────────────────────────────────────────────
    def _snap(self) -> dict | None:
        fid = self.fid()
        return next((c for c in self.engine.snapshot()['commanders'] if c['fid'] == fid), None)

    def _who_changed(self) -> None:
        self.ev_status.setText('')
        self.form.reset()
        self.refresh(force=True)

    def view_html(self, c: dict | None) -> str:
        if c is None:
            return "<p class='dim'>No commanders found</p>"
        if not self.engine.settings.prefs(c['fid']).get('events', True):
            return f"<p class='dim'>CMDR {c['name']} is not taking part in squadron events</p>"
        if not c['verified']:
            return f"<p class='dim'>CMDR {c['name']} is not verified with Frontier</p>"
        out = []
        line = journal_line(c)
        if line:
            bad = bool(c.get('events_note')) or line.startswith('Journal read failed')
            out.append(f"<p style='color:#f8c45c'>{html.escape(line)}</p>" if bad else f"<p class='dim'>{html.escape(line)}</p>")
        ev = c.get('events') or {}
        events = [e for e in ev.get('events') or [] if e.get('state') != 'cancelled'] if c.get('events') else None
        if events is None:
            out.append("<p class='dim'>Reading your squadron's events…</p>")
        elif not events:
            out.append("<p class='dim'>No events running for your squadron.</p>")
        for e in events or []:
            out.append(S.event_html(e, c.get('pub_id')))
        return ''.join(out)

    def refresh(self, force: bool = False) -> None:
        if not (force or self.isVisible()):
            return
        cm = self.engine.snapshot()['commanders']
        fids = [c['fid'] for c in cm]
        if [self.who.itemData(i) for i in range(self.who.count())] != fids:
            cur = self.fid()
            self.who.blockSignals(True)
            self.who.clear()
            for c in cm:
                lead = ' · leader' if c.get('verified') and c.get('leader_of') is not None else ''
                self.who.addItem(f"CMDR {c['name']}{lead}", c['fid'])
            lead_first = next((i for i, c in enumerate(cm) if c.get('verified') and c.get('leader_of') is not None),
                              0)
            self.who.setCurrentIndex(fids.index(cur) if cur in fids else (lead_first if cm else -1))
            self.who.blockSignals(False)
            self.form.reset()
        c = self._snap()
        html = self.view_html(c)
        if html != self._html:
            bar = self.view.verticalScrollBar().value()
            self.view.setHtml(html)
            self.view.verticalScrollBar().setValue(bar)
            self._html = html
        ok = bool(c and c['verified'])
        self.join_btn.setEnabled(ok)
        self.sync_btn.setEnabled(ok)
        lead = ok and c.get('leader_of') is not None
        self.tabs.setTabVisible(1, lead)
        if not lead and self.tabs.currentIndex() == 1:
            self.tabs.setCurrentIndex(0)
        if lead:
            self.form.load_names()
            ev = c.get('events') or {}
            self.form.fill(ev.get('events') or [])
            self.form.set_webhook(bool(ev.get('webhook')))

    def _join(self) -> None:
        c = self._snap()
        if not c:
            return
        code, ok = QInputDialog.getText(self, 'Squad Goals', f"Invitation code for CMDR {c['name']}:")
        if not ok or not code.strip():
            return
        fid = c['fid']

        def done(j, err):
            self.ev_status.setText(str(err) if err is not None else
                                   f"You are in {(j.get('event') or {}).get('title') or 'the event'}.")
            self.refresh(force=True)
        self.call(lambda: self.engine.event_join(fid, code.strip()), done)

    def _sync(self) -> None:
        fid = self.fid()
        if fid:
            self.engine.sync_events_now(fid)
            self.ev_status.setText('Reading your events, and your journal from Frontier, now.')
