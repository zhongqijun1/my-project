# -*- coding: utf-8 -*-
import time
import os
import csv
import random
import re
from datetime import datetime, timedelta
from urllib.parse import quote, urljoin
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# ================== 配置区（路径通用化） ==================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
file_path = os.path.join(BASE_DIR, 'keywords.txt')
output_csv = os.path.join(BASE_DIR, 'zhihu_results.csv')

CHROMEDRIVER_PATH = r'E:\Chrome\chromedriver-win64\chromedriver.exe'
REAL_CHROME_VERSION = "129.0.6668.90"
USER_AGENT = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{REAL_CHROME_VERSION} Safari/537.36"
FIXED_USER_DATA_DIR = os.path.join(BASE_DIR, 'zhihu_profile')


# ================== 时间解析工具函数（增强版） ==================
def parse_zhihu_time(time_text: str, now: datetime = None) -> datetime:
    if now is None:
        now = datetime.now()
    clean = re.sub(r'[\s\u3000\n\r\t]+', ' ', time_text.strip())

    # 刚刚 / 几秒前
    if "刚" in clean or "秒" in clean:
        return now

    # 分钟
    minute_match = re.search(r'(\d+)\s*分?钟', clean)
    if minute_match:
        return now - timedelta(minutes=int(minute_match.group(1)))

    # 小时
    hour_match = re.search(r'(\d+)\s*小?时', clean)
    if hour_match:
        return now - timedelta(hours=int(hour_match.group(1)))

    # 今天 HH:MM
    today_match = re.search(r'今天\s*(\d{1,2}):(\d{2})', clean)
    if today_match:
        h, m = map(int, today_match.groups())
        return now.replace(hour=h, minute=m, second=0, microsecond=0)

    # 昨天 HH:MM
    if "昨天" in clean:
        base = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        time_match = re.search(r'昨天\s*(\d{1,2}):(\d{2})', clean)
        if time_match:
            h, m = map(int, time_match.groups())
            return base.replace(hour=h, minute=m)
        return base

    # 前天（可选）
    if "前天" in clean:
        base = (now - timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
        time_match = re.search(r'前天\s*(\d{1,2}):(\d{2})', clean)
        if time_match:
            h, m = map(int, time_match.groups())
            return base.replace(hour=h, minute=m)
        return base

    # 月-日 格式（如 11-01）
    date_match = re.match(r'(\d{1,2})-(\d{1,2})', clean)
    if date_match:
        month, day = map(int, date_match.groups())
        year = now.year
        try:
            candidate = datetime(year, month, day)
        except ValueError:
            return now - timedelta(days=365)
        if candidate > now:
            candidate = datetime(year - 1, month, day)
        return candidate.replace(hour=0, minute=0, second=0, microsecond=0)

    return now - timedelta(days=365)


def is_within_last_24h(time_text: str, now: datetime = None) -> bool:
    if now is None:
        now = datetime.now()
    parsed = parse_zhihu_time(time_text, now)
    return (now - parsed) <= timedelta(hours=24)


# ================== Selenium 初始化 ==================
def init_driver(driver_path):
    chrome_options = Options()
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--lang=zh-CN")
    chrome_options.add_argument(f"--user-data-dir={FIXED_USER_DATA_DIR}")
    chrome_options.add_argument(f"user-agent={USER_AGENT}")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument("--disable-infobars")
    chrome_options.add_argument("--start-maximized")

    service = Service(executable_path=driver_path)
    driver = webdriver.Chrome(service=service, options=chrome_options)

    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 });
            Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });
            delete navigator.__proto__.webdriver;
            window.outerWidth = window.screen.availWidth;
            window.outerHeight = window.screen.availHeight;
            window.chrome = { runtime: {} };
            Webdriver = undefined;
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
            );
        '''
    })
    return driver


# ================== 滚动加载 ==================
def scroll_and_load_more(driver, max_attempts=5):
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(max_attempts):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(random.uniform(1.2, 2.0))
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


# ================== 人工验证等待 ==================
def wait_for_human_verification(driver, max_wait=60):
    start = time.time()
    while "unhuman" in driver.current_url or "signin" in driver.current_url:
        if time.time() - start > max_wait:
            raise Exception("验证超时，请确保登录状态正常")
        print("   检测到验证页，等待手动处理（滑块/扫码）...")
        time.sleep(3)


# ================== 提取时间（多 selector 尝试） ==================
def extract_time_from_item(item):
    selectors = [
        ".SearchItem-time",
        ".ContentItem-time",
        ".ContentItem-action span",
        ".ContentItem-meta span",
        ".meta-item",
        "span[title]",
    ]
    for sel in selectors:
        try:
            elem = item.find_element(By.CSS_SELECTOR, sel)
            text = elem.text.strip()
            if re.search(r'(小时|分钟|昨天|今天|前天|\d+-\d+|刚)', text):
                return text
        except:
            continue
    return "未知"


# ================== 抓取搜索结果 ==================
def scrape_search_results(keyword, driver):
    try:
        print("  访问知乎首页...")
        driver.get("https://www.zhihu.com")
        time.sleep(2 + random.uniform(0, 1))
        wait_for_human_verification(driver)

        search_url = f'https://www.zhihu.com/search?type=content&q={quote(keyword)}'
        print(f"  跳转搜索页: {search_url}")
        driver.get(search_url)
        time.sleep(2 + random.uniform(0, 1))
        wait_for_human_verification(driver)

        scroll_and_load_more(driver, max_attempts=4)

        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.List-item"))
            )
        except:
            print("  搜索结果未加载，保存截图...")
            driver.save_screenshot("zhihu_debug.png")
            return []

        list_items = driver.find_elements(By.CSS_SELECTOR, "div.List-item")
        results = []
        seen_hrefs = set()
        now = datetime.now()

        for item in list_items:
            try:
                # 提取链接
                link_elem = item.find_element(
                    By.XPATH,
                    ".//a[contains(@href, '/question') or contains(@href, '/p/') or contains(@href, '/answer/')]"
                )
                href = link_elem.get_attribute("href")
                if not href or href in seen_hrefs:
                    continue
                seen_hrefs.add(href)

                # 提取标题
                title_elem = None
                try:
                    title_elem = item.find_element(By.CSS_SELECTOR, "h2 a, .ContentItem-title a, strong a, a[href^='/question'], a[href^='/p/']")
                except:
                    title_elem = link_elem
                title = title_elem.text.strip()
                if not title or len(title) < 4:
                    continue

                # 提取摘要
                excerpt = ""
                try:
                    desc_candidates = item.find_elements(By.CSS_SELECTOR, "p, .RichText, .RichContent, .ContentItem-meta ~ div, div:not(.ContentItem-time):not(.SearchItem-time)")
                    for elem in desc_candidates:
                        txt = elem.text.strip()
                        if txt and txt != title and len(txt) > 10 and not re.search(r'(小时|分钟|昨天|今天|\d+-\d+|刚|前天)', txt):
                            excerpt = re.sub(r'\s+', ' ', txt)[:150]
                            break
                except Exception as e:
                    pass

                # 提取时间
                time_text = extract_time_from_item(item)

                # 时间过滤
                # if time_text != "未知" and not is_within_last_24h(time_text, now):
                #     print(f"     跳过旧内容（{time_text}）: {title[:20]}...")
                #     continue

                full_url = urljoin("https://www.zhihu.com", href)
                results.append((title, excerpt or "无摘要", full_url, time_text))
                print(f"    保留（{time_text}）: {title[:30]}...")

                if len(results) >= 50:
                    break

            except Exception as e:
                print(f"    解析单条失败: {e}")
                continue

        return results

    except Exception as e:
        print(f"  抓取异常: {e}")
        driver.save_screenshot(f"error_{keyword}_{int(time.time())}.png")
        return []


# ================== 主程序 ==================
if __name__ == '__main__':
    os.makedirs(FIXED_USER_DATA_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)

    # 初始化 CSV（写 header）
    if not os.path.exists(output_csv):
        with open(output_csv, 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerow(['关键词', '标题', '摘要', '链接', '发布时间'])

    # 读取关键词
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            keywords = [line.strip() for line in f if line.strip()]
        if not keywords:
            print("关键词文件为空")
            exit(1)
    except FileNotFoundError:
        print(f"文件未找到: {file_path}")
        exit(1)

    print(f"共 {len(keywords)} 个关键词，开始搜索...\n")

    driver = None
    global_seen_urls = set()

    try:
        driver = init_driver(CHROMEDRIVER_PATH)

        for i, keyword in enumerate(keywords, 1):
            print(f"\n [{i}/{len(keywords)}] 正在搜索关键词: {keyword}")
            results = scrape_search_results(keyword, driver)

            new_rows = []
            for title, excerpt, url, time_text in results:
                if url in global_seen_urls:
                    continue
                global_seen_urls.add(url)
                new_rows.append([keyword, title, excerpt, url, time_text])

            # 增量写入
            if new_rows:
                with open(output_csv, 'a', encoding='utf-8-sig', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerows(new_rows)
                print(f"   保存 {len(new_rows)} 条新结果")

            time.sleep(2 + random.uniform(0.5, 1.5))

        print(f"\n 全部任务完成！结果保存至：{output_csv}")

    except KeyboardInterrupt:
        print("\n用户中断")
    except Exception as e:
        print(f"\n 严重错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if driver:
            try:
                driver.quit()
                print(" 浏览器已关闭")
            except Exception as e:
                print(f" 关闭浏览器异常: {e}")

    print(f"\n 程序结束。")