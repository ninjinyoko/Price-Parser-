import streamlit as st
import pandas as pd
from bs4 import BeautifulSoup
import re
import io

# 設定網頁標題
st.set_page_config(page_title="MSI PB Tech Parser", layout="wide")
st.title(" PB Tech Promo Price Parser")

def parse_pb_content(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    # 定位商品卡片容器
    product_cards = soup.find_all('div', class_='js-product-card')
    records = []
    
    for card in product_cards:
        record = {}
        
        # 1. 抓取產品名稱
        title_tag = card.select_one(".product-details-info .product-title-holder, .product-title")
        record['Product Title'] = title_tag.get_text(strip=True) if title_tag else "N/A"
        
        # 2. 抓取 MPN (針對截圖結構修正)
        mpn_value = "N/A"
        
        # 策略 A：尋找文字為 MPN: 的 div 標籤，並取得它的下一個兄弟節點
        mpn_label = card.find("div", string=re.compile(r'MPN:', re.I))
        if mpn_label and mpn_label.find_next_sibling("div"):
            mpn_value = mpn_label.find_next_sibling("div").get_text(strip=True)
        
        # 策略 B：若 A 失敗，回歸原本的表格抓取邏輯
        if mpn_value == "N/A":
            attr_table = card.find('table', class_='product-attr-table')
            if attr_table:
                for row in attr_table.find_all('tr'):
                    text = row.get_text(separator=':', strip=True)
                    if ':' in text:
                        parts = text.split(':', 1)
                        if 'MPN' in parts[0].upper():
                            mpn_value = parts[1].strip()
                            break
        record['MPN'] = mpn_value
        
        # 3. 原價抓取邏輯 (完全不動)
        main_price = "N/A"
        price_selectors = [".price", ".ps-price span", ".ginc .full-price"]
        for selector in price_selectors:
            tag = card.select_one(selector)
            if tag:
                price_text = tag.get_text(strip=True)
                match = re.search(r'\$\s*([\d,]+\.?\d*)', price_text)
                if match:
                    main_price = match.group(1).replace(',', '')
                    break
        record['Price (Inc. GST)'] = main_price

        # 4. Promo Price 抓取並自動乘以 1.15 (稅後修正)
        promo_price = "No Coupon"
        promo_tag = card.select_one(".fw-semibold")
        
        if promo_tag:
            promo_text = promo_tag.get_text(strip=True)
            promo_match = re.search(r'\$\s*([\d,]+\.?\d*)', promo_text)
            if promo_match:
                # 取得原始金額 (稅前)
                raw_val = float(promo_match.group(1).replace(',', ''))
                # 直接乘以 1.15 並保留兩位小數
                tax_inclusive_val = raw_val * 1.15
                promo_price = f"{tax_inclusive_val:.2f}"
        
        record['Promo Price (Coupon)'] = promo_price
        
        if record:
            records.append(record)
            
    return records

st.info("💡 Press Ctrl+U  after PB TECH page is fully load to copy source code，and save as .txt to upload. ")

uploaded_file = st.file_uploader("Upload PB TECH Source Code (TXT/HTML)", type=["txt", "html"])

if uploaded_file:
    content = uploaded_file.read().decode("utf-8")
    if st.button("Start Parsing"):
        data = parse_pb_content(content)
        if data:
            df = pd.DataFrame(data)
            st.success(f"✅ 成功解析 {len(df)} 筆商品資料！")
            st.dataframe(df, use_container_width=True)
            
            # 下載 Excel
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False)
            st.download_button("Download Excel", output.getvalue(), file_name="MSI_PB_Price.xlsx")