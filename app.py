from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import csv
import io
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)

DB_NAME = os.path.join(BASE_DIR, "kamus.db")

# Kosakata tambahan Jawa-Indonesia untuk fitur translator dua arah.
# Data ini dipakai sebagai pelengkap dari database kamus yang sudah ada.
VOCAB_PAIRS = [('sugeng', 'selamat'), ('rawuh', 'datang'), ('matur nuwun', 'terima kasih'), ('nuwun', 'makasih'), ('trampil', 'pintar'), ('alon', 'pelan'), ('cepet', 'cepat'), ('lejit', 'lari'), ('lungguh', 'duduk'), ('ngadeg', 'berdiri'), ('mangan', 'makan'), ('ngombe', 'minum'), ('turu', 'tidur'), ('tangi', 'bangun'), ('mlebu', 'masuk'), ('metu', 'keluar'), ('deleng', 'melihat'), ('maca', 'membaca'), ('nulis', 'menulis'), ('sinau', 'belajar'), ('kerja', 'bekerja'), ('tuku', 'beli'), ('adol', 'jual'), ('golek', 'mencari'), ('nemu', 'menemukan'), ('weruh', 'tahu'), ('ngrungokake', 'mendengarkan'), ('ngomong', 'berbicara'), ('nyanyi', 'bernyanyi'), ('masak', 'memasak'), ('resik', 'bersih'), ('reged', 'kotor'), ('ambruk', 'runtuh'), ('kebon', 'kebun'), ('imah', 'rumah'), ('lawang', 'pintu'), ('saka', 'dari'), ('menyang', 'ke'), ('bebarengan', 'bersama'), ('dhewekan', 'sendirian'), ('kanca', 'teman'), ('emak', 'ibu'), ('kakang', 'kakak'), ('adhik', 'adik'), ('putu', 'cucu'), ('duwe', 'mempunyai'), ('ora', 'tidak'), ('nggih', 'iya'), ('niku', 'itu'), ('iki', 'ini'), ('kene', 'sini'), ('kon', 'sana'), ('nganti', 'sampai'), ('saiki', 'sekarang'), ('mengko', 'nanti'), ('awan', 'siang'), ('wengi', 'malam'), ('esuk', 'pagi'), ('crita', 'cerita'), ('krungu', 'mendengar'), ('ketemu', 'bertemu'), ('kangen', 'rindu'), ('ngenteni', 'menunggu'), ('paring', 'memberi'), ('nampa', 'menerima'), ('tulung', 'tolong'), ('tembung', 'kata'), ('ukara', 'kalimat'), ('atine', 'hati'), ('weteng', 'perut'), ('sirah', 'kepala'), ('sikil', 'kaki'), ('mripat', 'mata'), ('ilat', 'lidah'), ('kuping', 'telinga'), ('irung', 'hidung'), ('balung', 'tulang'), ('montor', 'motor'), ('kreta', 'kereta'), ('sepur', 'kereta api'), ('tukang', 'penjual'), ('lapak', 'kios'), ('rega', 'harga'), ('dhuwit', 'uang'), ('celengan', 'tabungan'), ('rembug', 'diskusi'), ('kebak', 'penuh'), ('bakul', 'pedagang'), ('sandhi', 'kata sandi'), ('ndangu', 'berkata'), ('pethak', 'putih'), ('ireng', 'hitam'), ('abang', 'merah'), ('wungu', 'ungu'), ('ijo', 'hijau'), ('werna', 'warna'), ('lara', 'sakit'), ('mari', 'sembuh'), ('mbayar', 'membayar'), ('panjar', 'deposit'), ('nyicil', 'mencicil'), ('antaran', 'pengiriman'), ('pilih', 'memilih'), ('lentera', 'lampu'), ('panggonan', 'tempat'), ('kranjang', 'keranjang'), ('mlayu', 'berlari'), ('kumpul', 'berkumpul'), ('biyen', 'dulu'), ('srengenge', 'matahari'), ('udan', 'hujan'), ('udhara', 'udara'), ('seneng', 'senang'), ('angel', 'sulit'), ('kuciwa', 'kecewa'), ('ojok', 'jangan'), ('mikir', 'berpikir'), ('ngicip', 'mencicipi'), ('masang', 'memasang'), ('ngilang', 'hilang'), ('nyiyap', 'menyiapkan'), ('ngresiki', 'membersihkan'), ('gawe', 'membuat'), ('ngrampungake', 'menyelesaikan'), ('ngapalke', 'menghafal'), ('nyeluk', 'memanggil'), ('nyetir', 'mengemudi'), ('njupuk', 'mengambil'), ('nyimpen', 'menyimpan'), ('ngoper', 'mengoper'), ('ngetokake', 'mengeluarkan'), ('pacelathon', 'percakapan'), ('jeneng', 'nama'), ('urip', 'hidup'), ('marem', 'puas'), ('luweh', 'lebih'), ('sithik', 'sedikit'), ('akeh', 'banyak'), ('prabot', 'perabot'), ('angsal', 'mendapat'), ('gampil', 'mudah'), ('nderek', 'ikut'), ('atur', 'mengatur'), ('raket', 'rapat'), ('wangi', 'harum'), ('entuk', 'memperoleh'), ('sajrone', 'selama'), ('ragad', 'biaya')]

VOCAB_PAIRS = [
    (jawa.strip(), indonesia.strip())
    for jawa, indonesia in VOCAB_PAIRS
    if jawa.strip() and indonesia.strip() and jawa.strip().lower() != indonesia.strip().lower()
]

WORD_RE = re.compile(r"[\w'’-]+|[^\w\s]+", re.UNICODE)

PRONUNCIATION_TIPS = [
    ("ng", "seperti bunyi 'ng' pada kata 'sangat'"),
    ("ny", "seperti bunyi 'ny' pada kata 'nyala'"),
    ("dh", "dibaca tebal, mirip huruf 'd' dengan tekanan ringan"),
    ("th", "dibaca tebal, mirip huruf 't' dengan tekanan ringan"),
    ("c", "dibaca seperti bunyi 'c' pada kata 'cinta'"),
]

DEFAULT_PRONUNCIATION_NOTE = (
    "Masukkan teks bahasa Jawa atau Indonesia lalu klik Terjemahkan "
    "untuk melihat keterangan baca bahasa Jawa."
)


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kamus (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            indonesia TEXT NOT NULL,
            ngoko TEXT,
            krama TEXT,
            krama_inggil TEXT,
            arti TEXT,
            contoh TEXT
        )
    """)

    # Tidak mengisi data awal otomatis.
    # Dengan begini, jika semua kata dihapus dari admin, jumlah kosakata aktif benar-benar menjadi 0.
    conn.commit()
    conn.close()


def _clean_word(value):
    return (value or "").strip()


def _add_mapping(dictionary, source, target):
    source = _clean_word(source)
    target = _clean_word(target)

    if not source or not target:
        return

    if source.lower() == target.lower():
        return

    dictionary[source.lower()] = target


def get_database_vocab_count():
    """Hitung jumlah kosakata aktif dari tabel database saja."""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM kamus")
        total = cursor.fetchone()[0]
        conn.close()
        return total
    except sqlite3.Error:
        return 0


LANGUAGE_LEVELS = {
    "ngoko": "Ngoko",
    "krama": "Krama",
    "krama_inggil": "Krama Inggil",
}


def normalize_language_level(level):
    """Pastikan pilihan tingkat bahasa aman dan valid."""
    return level if level in LANGUAGE_LEVELS else "ngoko"


def _pick_javanese_by_level(row, target_level):
    """Ambil hasil Jawa sesuai pilihan, lalu fallback jika kolom pilihan kosong."""
    target_level = normalize_language_level(target_level)

    ngoko = _clean_word(row["ngoko"])
    krama = _clean_word(row["krama"])
    krama_inggil = _clean_word(row["krama_inggil"])

    pilihan = {
        "ngoko": ngoko,
        "krama": krama,
        "krama_inggil": krama_inggil,
    }

    return pilihan.get(target_level) or ngoko or krama or krama_inggil


def build_translation_maps(target_level="ngoko"):
    """Gabungkan kosakata bawaan dan isi database menjadi kamus dua arah.

    Untuk Indonesia -> Jawa, hasil database mengikuti pilihan tingkat bahasa:
    Ngoko, Krama, atau Krama Inggil. Jika kolom pilihan kosong, sistem memakai
    varian Jawa lain yang tersedia agar terjemahan tetap muncul.
    """
    target_level = normalize_language_level(target_level)
    jv_to_id = {}
    id_to_jv = {}

    for jawa, indonesia in VOCAB_PAIRS:
        _add_mapping(jv_to_id, jawa, indonesia)
        _add_mapping(id_to_jv, indonesia, jawa)

    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT indonesia, ngoko, krama, krama_inggil FROM kamus")
        rows = cursor.fetchall()
        conn.close()
    except sqlite3.Error:
        rows = []

    for row in rows:
        indonesia = _clean_word(row["indonesia"])
        ngoko = _clean_word(row["ngoko"])
        krama = _clean_word(row["krama"])
        krama_inggil = _clean_word(row["krama_inggil"])

        for jawa_word in (ngoko, krama, krama_inggil):
            _add_mapping(jv_to_id, jawa_word, indonesia)

        pilihan_jawa = _pick_javanese_by_level(row, target_level)
        _add_mapping(id_to_jv, indonesia, pilihan_jawa)

    return jv_to_id, id_to_jv


def _apply_case(original, replacement):
    if not original or not replacement:
        return replacement
    if original.isupper():
        return replacement.upper()
    if original[0].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def translate_by_tokens(text, lookup):
    def replace(match):
        token = match.group(0)
        translated = lookup.get(token.lower())
        if translated:
            return _apply_case(token, translated)
        return token

    return WORD_RE.sub(replace, text)


def translate_by_phrases_then_tokens(text, lookup):
    translated_text = text

    phrase_keys = sorted(
        [key for key in lookup.keys() if " " in key],
        key=len,
        reverse=True,
    )

    for phrase in phrase_keys:
        pattern = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)

        def replace_phrase(match):
            return _apply_case(match.group(0), lookup[phrase])

        translated_text = pattern.sub(replace_phrase, translated_text)

    return translate_by_tokens(translated_text, lookup)


def translate_text(text, direction, target_level="ngoko"):
    text = _clean_word(text)
    if not text:
        return ""

    target_level = normalize_language_level(target_level)
    jv_to_id, id_to_jv = build_translation_maps(target_level)
    lookup = jv_to_id if direction == "jv-to-id" else id_to_jv

    direct = lookup.get(text.lower())
    if direct:
        return _apply_case(text, direct)

    return translate_by_phrases_then_tokens(text, lookup)


def get_javanese_pronunciation_note(text):
    phrase = _clean_word(text)
    if not phrase:
        return DEFAULT_PRONUNCIATION_NOTE

    lower = phrase.lower()
    found = [
        f"`{seq}` {description}"
        for seq, description in PRONUNCIATION_TIPS
        if seq in lower
    ]

    if not found:
        return (
            f'Cara membaca bahasa Jawa untuk "{phrase}": gunakan ejaan seperti bahasa Indonesia, '
            "dengan vokal yang dibaca jelas."
        )

    return f'Cara membaca bahasa Jawa untuk "{phrase}": {", ".join(found)}.'


@app.route("/", methods=["GET", "POST"])
def index():
    keyword = request.args.get("q", "").strip()
    hasil = []
    source_text = ""
    direction = "jv-to-id"
    target_level = "ngoko"
    translation = None
    pronunciation_note = DEFAULT_PRONUNCIATION_NOTE
    # Jumlah kosakata aktif di dashboard mengikuti isi database/admin saja,
    # bukan kosakata bawaan translator.
    vocab_count = get_database_vocab_count()

    if request.method == "POST":
        source_text = request.form.get("source_text", "").strip()
        direction = request.form.get("direction", "jv-to-id")
        target_level = normalize_language_level(request.form.get("target_level", "ngoko"))
        if direction not in ("jv-to-id", "id-to-jv"):
            direction = "jv-to-id"

        translation = translate_text(source_text, direction, target_level)
        current_javanese = translation if direction == "id-to-jv" else source_text
        pronunciation_note = get_javanese_pronunciation_note(current_javanese)

    if keyword:
        conn = get_db()
        cursor = conn.cursor()
        search = f"%{keyword}%"

        cursor.execute("""
            SELECT * FROM kamus
            WHERE indonesia LIKE ?
               OR ngoko LIKE ?
               OR krama LIKE ?
               OR krama_inggil LIKE ?
               OR arti LIKE ?
            ORDER BY indonesia ASC
        """, (search, search, search, search, search))

        hasil = cursor.fetchall()
        conn.close()

    return render_template(
        "index.html",
        keyword=keyword,
        hasil=hasil,
        source_text=source_text,
        direction=direction,
        target_level=target_level,
        target_level_label=LANGUAGE_LEVELS.get(target_level, "Ngoko"),
        language_levels=LANGUAGE_LEVELS,
        translation=translation,
        pronunciation_note=pronunciation_note,
        vocab_count=vocab_count,
    )


@app.route("/detail/<int:id>")
def detail(id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM kamus WHERE id = ?", (id,))
    data = cursor.fetchone()

    conn.close()

    if data is None:
        return "Data kata tidak ditemukan", 404

    return render_template("detail.html", data=data)


@app.route("/admin")
def admin():
    keyword = request.args.get("keyword", "").strip()

    conn = get_db()
    cursor = conn.cursor()

    if keyword:
        search = f"%{keyword}%"
        cursor.execute("""
            SELECT * FROM kamus
            WHERE indonesia LIKE ?
               OR ngoko LIKE ?
               OR krama LIKE ?
               OR krama_inggil LIKE ?
               OR arti LIKE ?
               OR contoh LIKE ?
            ORDER BY indonesia ASC
        """, (search, search, search, search, search, search))
    else:
        cursor.execute("SELECT * FROM kamus ORDER BY indonesia ASC")

    data = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM kamus")
    total_data = cursor.fetchone()[0]
    conn.close()

    return render_template(
        "admin.html",
        data=data,
        keyword=keyword,
        total_data=total_data,
    )


@app.route("/admin/tambah", methods=["GET", "POST"])
def tambah():
    if request.method == "POST":
        indonesia = request.form["indonesia"]
        ngoko = request.form["ngoko"]
        krama = request.form["krama"]
        krama_inggil = request.form["krama_inggil"]
        arti = request.form["arti"]
        contoh = request.form["contoh"]

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO kamus 
            (indonesia, ngoko, krama, krama_inggil, arti, contoh)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (indonesia, ngoko, krama, krama_inggil, arti, contoh))

        conn.commit()
        conn.close()

        return redirect(url_for("admin"))

    return render_template("form.html", mode="Tambah", data=None)


@app.route("/admin/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == "POST":
        indonesia = request.form["indonesia"]
        ngoko = request.form["ngoko"]
        krama = request.form["krama"]
        krama_inggil = request.form["krama_inggil"]
        arti = request.form["arti"]
        contoh = request.form["contoh"]

        cursor.execute("""
            UPDATE kamus
            SET indonesia = ?,
                ngoko = ?,
                krama = ?,
                krama_inggil = ?,
                arti = ?,
                contoh = ?
            WHERE id = ?
        """, (indonesia, ngoko, krama, krama_inggil, arti, contoh, id))

        conn.commit()
        conn.close()

        return redirect(url_for("admin"))

    cursor.execute("SELECT * FROM kamus WHERE id = ?", (id,))
    data = cursor.fetchone()
    conn.close()

    return render_template("form.html", mode="Edit", data=data)


@app.route("/admin/hapus/<int:id>", methods=["POST"])
def hapus(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM kamus WHERE id = ?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/admin/upload", methods=["GET", "POST"])
def upload():
    pesan = None

    if request.method == "POST":
        file = request.files.get("file_csv")

        if not file or file.filename == "":
            pesan = "File belum dipilih."
            return render_template("upload.html", pesan=pesan)

        if not file.filename.endswith(".csv"):
            pesan = "File harus berformat .csv"
            return render_template("upload.html", pesan=pesan)

        isi_file = file.read().decode("utf-8-sig")
        stream = io.StringIO(isi_file)

        try:
            sample = isi_file[:1024]
            dialect = csv.Sniffer().sniff(sample, delimiters=",;")
            reader = csv.DictReader(stream, dialect=dialect)
        except Exception:
            stream.seek(0)
            reader = csv.DictReader(stream)

        jumlah_berhasil = 0

        conn = get_db()
        cursor = conn.cursor()

        for row in reader:
            indonesia = row.get("indonesia", "").strip()
            ngoko = row.get("ngoko", "").strip()
            krama = row.get("krama", "").strip()
            krama_inggil = row.get("krama_inggil", "").strip()
            arti = row.get("arti", "").strip()
            contoh = row.get("contoh", "").strip()

            if indonesia:
                cursor.execute("""
                    INSERT INTO kamus 
                    (indonesia, ngoko, krama, krama_inggil, arti, contoh)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (indonesia, ngoko, krama, krama_inggil, arti, contoh))

                jumlah_berhasil += 1

        conn.commit()
        conn.close()

        pesan = f"Upload berhasil. {jumlah_berhasil} data kata berhasil ditambahkan."

    return render_template("upload.html", pesan=pesan)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
