import requests
import csv
import sys
import io
import time
from urllib.parse import urlparse

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# === CONFIGURATION ===
API_KEY = "cce8ac1aa6f8d21ac83a5c6ca1c0ebe0635afc464b431041639b8223b96d2059"

# Target shopping sites - All Gen Z fashion platforms
SHOPPING_SITES = {
    "myntra": ["myntra.com"],
    "ajio": ["ajio.com"],
    "bewakoof": ["bewakoof.com"],
    "souled_store": ["thesouledstore.com", "souledstore.com"],
    "urbanic": ["urbanic.com"],
    "newme": ["newme.in"],
    "snitch": ["snitch.co.in"],
    "hm": ["hm.com", "h&m"],
    "zara": ["zara.com"],
    "nykaa": ["nykaa.com", "nykaa fashion"],
    "styched": ["styched.com"],
    "colorcapital": ["colorcapital.in", "color capital", "colour capital"],
    "flipkart": ["flipkart.com"],
    "meesho": ["meesho.com"]
}

def extract_domain(url):
    """Extract clean domain from URL"""
    try:
        parsed = urlparse(url.lower())
        domain = parsed.netloc.replace('www.', '')
        return domain
    except:
        return ""

def identify_site(url):
    """Identify which shopping site the URL belongs to"""
    domain = extract_domain(url)
    url_lower = url.lower()
    
    for site_key, site_patterns in SHOPPING_SITES.items():
        for pattern in site_patterns:
            if pattern in domain or pattern in url_lower:
                return site_key
    return None

def check_brand_exact_match(product_data, target_brand):
    """
    STRICT brand verification - Check if brand name appears in product
    Returns True only if exact brand match found
    """
    title = product_data.get("title", "").lower()
    source = product_data.get("source", "").lower()
    link = product_data.get("link", "").lower()
    
    # Convert target brand to lowercase
    brand_lower = target_brand.lower()
    
    # Generate brand variations
    brand_variations = [
        brand_lower,
        brand_lower.replace(" ", ""),  # "color capital" -> "colorcapital"
        brand_lower.replace("color", "colour"),  # "color" -> "colour"
        brand_lower.replace("colour", "color"),  # "colour" -> "color"
    ]
    
    # Check all variations
    for brand_var in brand_variations:
        if brand_var in title or brand_var in source or brand_var in link:
            return True
    
    return False

def search_image_on_serpapi(image_url):
    """
    Perform visual image search using SerpAPI Google Lens
    """
    params = {
        "engine": "google_lens",
        "url": image_url,
        "hl": "en",
        "country": "in",
        "api_key": API_KEY
    }
    
    try:
        response = requests.get("https://serpapi.com/search.json", params=params, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"      API Error: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"      Exception: {str(e)}")
        return None

def extract_product_info(visual_matches, target_brand):
    """
    Extract product URLs and prices from visual matches
    Only include products that match the target brand
    """
    # Initialize result structure for all sites
    results = {}
    for site_key in SHOPPING_SITES.keys():
        results[site_key] = {
            "url": "Not Found",
            "price": "N/A"
        }
    
    if not visual_matches:
        return results, 0
    
    brand_matches = 0
    rejected = 0
    
    # Process each match
    for match in visual_matches:
        link = match.get("link", "")
        if not link:
            continue
        
        # Identify which site this product is from
        site_key = identify_site(link)
        if not site_key:
            continue
        
        # CRITICAL: Verify brand match
        if not check_brand_exact_match(match, target_brand):
            rejected += 1
            continue
        
        # Skip if we already found a product for this site
        if results[site_key]["url"] != "Not Found":
            continue
        
        # Extract price
        price_info = match.get("price", {})
        if isinstance(price_info, dict):
            price = price_info.get("value", "N/A")
        else:
            price = price_info if price_info else "N/A"
        
        # Save result
        results[site_key] = {
            "url": link,
            "price": price if price != "N/A" else "Check site"
        }
        
        brand_matches += 1
        
        # Get site name for display
        site_display = site_key.upper().replace("_", " ")
        title = match.get("title", "")[:50]
        print(f"      ✓ {site_display}: {title}... | {price}")
    
    return results, brand_matches, rejected

def process_products(input_csv, output_csv):
    """
    Main processing function - Read CSV, search products, save results
    """
    print("\n" + "="*80)
    print("BRAND-VERIFIED PRODUCT SEARCH ACROSS 14 FASHION SITES")
    print("="*80)
    
    # Read input CSV
    products = []
    with open(input_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            products.append({
                'brand': row.get('brand', ''),
                'gender': row.get('Gender', ''),
                'articleType': row.get('articleType', ''),
                'image': row.get('Front Image', '')
            })
    
    print(f"\nTotal Products: {len(products)}")
    print(f"Brand: {products[0]['brand'] if products else 'N/A'}")
    print(f"Sites: Myntra, Ajio, Bewakoof, Souled Store, Urbanic, NewMe, Snitch,")
    print(f"       H&M, Zara, Nykaa, Styched, Color Capital, Flipkart, Meesho")
    print("\nRule: ONLY products matching input brand will be saved")
    print("="*80)
    
    # Prepare CSV output with all sites
    fieldnames = ['brand', 'gender', 'articleType', 'image']
    for site_key in SHOPPING_SITES.keys():
        site_name = site_key.replace("_", " ").title()
        fieldnames.append(f'{site_key}_url')
        fieldnames.append(f'{site_key}_price')
    
    # Open CSV for progressive writing
    csv_file = open(output_csv, 'w', encoding='utf-8', newline='')
    writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
    writer.writeheader()
    csv_file.flush()
    
    print(f"\nOutput: {output_csv}")
    print("Writing results in REAL-TIME...\n")
    
    # Track statistics
    total_with_matches = 0
    total_sites_found = 0
    
    # Process each product
    for idx, product in enumerate(products, 1):
        print("="*80)
        print(f"[{idx}/{len(products)}] SEARCHING PRODUCT")
        print("="*80)
        print(f"  Brand: {product['brand']}")
        print(f"  Type: {product['gender']} {product['articleType']}")
        print(f"  Image: {product['image'][:65]}...")
        
        if not product['image']:
            print("  ⚠ No image URL - Skipping")
            # Write empty result
            row_data = create_csv_row(product, {})
            writer.writerow(row_data)
            csv_file.flush()
            continue
        
        # Search using SerpAPI
        print(f"  🔍 Analyzing image visually...")
        search_results = search_image_on_serpapi(product['image'])
        
        if not search_results:
            print("  ⚠ No results from API")
            row_data = create_csv_row(product, {})
            writer.writerow(row_data)
            csv_file.flush()
            continue
        
        visual_matches = search_results.get("visual_matches", [])
        print(f"  📊 Total matches found: {len(visual_matches)}")
        
        # Extract and filter by brand
        print(f"  🔎 Filtering for brand: {product['brand']}")
        site_results, brand_matches, rejected = extract_product_info(visual_matches, product['brand'])
        
        print(f"\n  ✅ Brand matches: {brand_matches}")
        print(f"  ❌ Rejected (wrong brand): {rejected}")
        
        # Count sites with matches
        sites_found = sum(1 for site_data in site_results.values() if site_data["url"] != "Not Found")
        
        if brand_matches > 0:
            total_with_matches += 1
            total_sites_found += sites_found
        
        # Write to CSV immediately
        row_data = create_csv_row(product, site_results)
        writer.writerow(row_data)
        csv_file.flush()
        
        print(f"  💾 Saved to CSV | Found on {sites_found} site(s)")
        
        # Rate limiting
        if idx < len(products):
            time.sleep(1)
        print()
    
    csv_file.close()
    
    # Final summary
    print("\n" + "="*80)
    print("SEARCH COMPLETED")
    print("="*80)
    print(f"Products processed: {len(products)}")
    print(f"Products with brand matches: {total_with_matches}")
    print(f"Average sites per product: {total_sites_found/len(products):.1f}")
    print(f"Output file: {output_csv}")
    print("="*80)

def create_csv_row(product, site_results):
    """Create CSV row with product info and all site results"""
    row = {
        'brand': product['brand'],
        'gender': product['gender'],
        'articleType': product['articleType'],
        'image': product['image']
    }
    
    # Add results for each site
    for site_key in SHOPPING_SITES.keys():
        if site_key in site_results:
            row[f'{site_key}_url'] = site_results[site_key]['url']
            row[f'{site_key}_price'] = site_results[site_key]['price']
        else:
            row[f'{site_key}_url'] = "Not Found"
            row[f'{site_key}_price'] = "N/A"
    
    return row

# === MAIN EXECUTION ===
if __name__ == "__main__":
    INPUT_FILE = "color_capital_unique.csv"
    OUTPUT_FILE = "brand_search_results.csv"
    
    print("\n" + "="*80)
    print("🔍 MULTI-SITE BRAND-VERIFIED PRODUCT SEARCH")
    print("="*80)
    print("Technology: Google Lens Visual Search (SerpAPI)")
    print("Brand Filter: STRICT - Only exact brand matches saved")
    print("Output Format: URL + Price per site")
    print("Real-time Save: See results as they're processed")
    print("="*80)
    
    process_products(INPUT_FILE, OUTPUT_FILE)
    
    print("\n✅ ALL DONE!")
    print(f"Check: {OUTPUT_FILE}")

