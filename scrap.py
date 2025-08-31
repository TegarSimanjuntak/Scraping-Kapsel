import csv
import time
import sys
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://books.toscrape.com/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; BookScraper/1.0; +https://example.com)"
}

DELAY_SECONDS = 1.0  # jeda antar request agar sopan

def get_soup(url: str) -> BeautifulSoup:
    """GET request dan balikan objek BeautifulSoup."""
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except requests.RequestException as e:
            if attempt == 2:
                raise
            time.sleep(1.5)
    # tidak akan sampai sini
    return None

def extract_book_cards(soup: BeautifulSoup, category_name: str):
    """Ambil data buku dari halaman listing (tanpa membuka halaman detail)."""
    books = []
    for article in soup.select("article.product_pod"):
        # Judul di attribute 'title' pada <h3><a ...>
        a = article.select_one("h3 a")
        title = a.get("title", "").strip()
        product_page_url = urljoin(BASE_URL, a.get("href", "").replace("../../", ""))

        # Harga (contoh: '£51.77')
        price_el = article.select_one(".price_color")
        price = price_el.get_text(strip=True) if price_el else ""

        # Availability (contoh: 'In stock (22 available)')
        avail_el = article.select_one(".instock.availability")
        availability = " ".join(avail_el.get_text(strip=True).split()) if avail_el else ""

        # Rating: class pada <p class="star-rating Three"> -> "Three"
        rating_el = article.select_one(".star-rating")
        rating = ""
        if rating_el and rating_el.has_attr("class"):
            # class biasanya ['star-rating', 'Three']
            classes = rating_el["class"]
            if len(classes) > 1:
                rating = classes[1]  # One, Two, Three, Four, Five

        # Image URL
        img_el = article.select_one("img")
        img_src = img_el.get("src", "") if img_el else ""
        image_url = urljoin(BASE_URL, img_src.replace("../../", ""))

        books.append({
            "title": title,
            "price": price,
            "availability": availability,
            "rating": rating,
            "category": category_name,
            "product_page_url": product_page_url,
            "image_url": image_url,
        })
    return books

def find_next_page(soup: BeautifulSoup, current_url: str) -> str:
    """Cek tombol next dan kembalikan URL halaman berikutnya (kalau ada)."""
    next_li = soup.select_one("li.next a")
    if not next_li:
        return None
    next_href = next_li.get("href", "")
    return urljoin(current_url, next_href)

def get_all_categories() -> list[tuple[str, str]]:
    """
    Ambil semua kategori dari sidebar.
    Return list of tuples: (category_name, category_url)
    """
    soup = get_soup(BASE_URL)
    cats = []
    for a in soup.select("div.side_categories ul li ul li a"):
        name = a.get_text(strip=True)
        href = a.get("href", "")
        url = urljoin(BASE_URL, href)
        cats.append((name, url))
    return cats

def scrape_category(category_name: str, category_url: str, sleep: float = DELAY_SECONDS):
    """
    Scrape satu kategori, telusuri semua halamannya.
    Yield list of book dicts per halaman untuk menghemat memori.
    """
    url = category_url
    page_idx = 1
    while url:
        print(f"[{category_name}] Halaman {page_idx} -> {url}")
        soup = get_soup(url)
        books = extract_book_cards(soup, category_name)
        yield books
        time.sleep(sleep)
        url = find_next_page(soup, url)
        page_idx += 1

def save_csv(rows: list[dict], filepath: str):
    """Simpan semua rows ke CSV."""
    if not rows:
        print("Tidak ada data untuk disimpan.")
        return
    fieldnames = list(rows[0].keys())
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Selesai: {filepath} ({len(rows)} baris)")

def main():
    try:
        categories = get_all_categories()
        if not categories:
            print("Gagal mengambil kategori.")
            sys.exit(1)

        all_rows = []
        for cat_name, cat_url in categories:
            for page_rows in scrape_category(cat_name, cat_url):
                all_rows.extend(page_rows)

        save_csv(all_rows, "books.csv")
    except KeyboardInterrupt:
        print("\nDibatalkan oleh pengguna.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
