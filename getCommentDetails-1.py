# -*- coding: utf-8 -*-
import time
import os
import csv
import re
import random
from datetime import datetime, timedelta
from urllib.parse import urljoin
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ================== 配置区 ==================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
output_csv = os.path.join(BASE_DIR, 'zhihu_comments.csv')

CHROMEDRIVER_PATH = r'E:\Chrome\chromedriver-win64\chromedriver.exe'
REAL_CHROME_VERSION = "129.0.6668.90"
USER_AGENT = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{REAL_CHROME_VERSION} Safari/537.36"
FIXED_USER_DATA_DIR = os.path.join(BASE_DIR, 'zhihu_profile')


# ================== 时间解析工具函数 ==================
def parse_zhihu_time(time_text: str, now: datetime = None) -> datetime:
    if now is None:
        now = datetime.now()
    clean = re.sub(r'[\s\u3000\n\r\t]+', ' ', time_text.strip())

    if "刚" in clean or "秒" in clean:
        return now

    minute_match = re.search(r'(\d+)\s*分?钟', clean)
    if minute_match:
        return now - timedelta(minutes=int(minute_match.group(1)))

    hour_match = re.search(r'(\d+)\s*小?时', clean)
    if hour_match:
        return now - timedelta(hours=int(hour_match.group(1)))

    today_match = re.search(r'今天\s*(\d{1,2}):(\d{2})', clean)
    if today_match:
        h, m = map(int, today_match.groups())
        return now.replace(hour=h, minute=m, second=0, microsecond=0)

    if "昨天" in clean:
        base = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        time_match = re.search(r'昨天\s*(\d{1,2}):(\d{2})', clean)
        if time_match:
            h, m = map(int, time_match.groups())
            return base.replace(hour=h, minute=m)
        return base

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


# ================== Selenium 初始化 ==================
def init_driver(driver_path):
    chrome_options = Options()
    # === 核心反检测参数 ===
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

    # === 抑制 GCM/QUOTA_EXCEEDED 等无关日志 ===
    chrome_options.add_argument("--disable-background-networking")
    chrome_options.add_argument("--disable-default-apps")
    chrome_options.add_argument("--disable-sync")
    chrome_options.add_argument("--metrics-recording-only")
    chrome_options.add_argument("--no-first-run")
    chrome_options.add_argument("--disable-background-timer-throttling")
    chrome_options.add_argument("--log-level=3")  # 只显示 FATAL 错误

    service = Service(executable_path=driver_path)
    driver = webdriver.Chrome(service=service, options=chrome_options)

    # === 注入 JS 绕过 webdriver 检测 ===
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


# ================== 滚动加载评论 ==================
def scroll_and_load_more(driver, max_attempts=10):
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(max_attempts):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(random.uniform(1.5, 2.5))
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


# ================== 展开折叠评论 ==================
def expand_folded_comment(comment_elem, driver):
    try:
        expand_btn = comment_elem.find_element(By.CSS_SELECTOR, ".ExpandButton, .ContentItem-expand")
        driver.execute_script("arguments[0].click();", expand_btn)
        time.sleep(0.5)
    except:
        pass  # 无展开按钮则跳过


# ================== 提取评论数据 ==================
def extract_comment_data(comment_elem, driver):
    try:
        # 尝试展开折叠内容
        expand_folded_comment(comment_elem, driver)

        # 用户名
        user_elem = comment_elem.find_element(By.CSS_SELECTOR, ".UserLink-link, .AuthorInfo-name")
        username = user_elem.text.strip() or "匿名用户"

        # 内容（优先从 .Comment-content 下找 RichText）
        content_selectors = [
            ".Comment-content .RichText",
            ".RichText.Comment-content",
            ".Comment-content",
            ".RichText"
        ]
        content = ""
        for sel in content_selectors:
            try:
                elem = comment_elem.find_element(By.CSS_SELECTOR, sel)
                content = elem.text.strip()
                if content:
                    break
            except:
                continue

        if not content:
            content = "[无法提取内容]"

        # 时间
        time_elem = comment_elem.find_element(By.CSS_SELECTOR, ".Comment-time, .ContentItem-time")
        time_text = time_elem.text.strip()
        parsed_time = parse_zhihu_time(time_text)

        # 点赞数：处理“赞”或数字
        like_elem = comment_elem.find_element(By.CSS_SELECTOR, ".VoteCount")
        likes_text = like_elem.text.strip()
        likes = "0" if likes_text in ("赞", "") else likes_text

        # 是否是回复
        reply_indicator = comment_elem.find_elements(By.CSS_SELECTOR, ".Comment-reply")
        is_reply = len(reply_indicator) > 0

        # 回复对象
        reply_to = ""
        if is_reply:
            try:
                reply_user = comment_elem.find_element(By.CSS_SELECTOR, ".Comment-reply .UserLink-link")
                reply_to = reply_user.text.strip()
            except:
                reply_to = "[未知]"

        return {
            "username": username,
            "content": content,
            "time": time_text,
            "parsed_time": parsed_time,
            "likes": likes,
            "is_reply": is_reply,
            "reply_to": reply_to
        }
    except Exception as e:
        print(f"  解析评论失败: {e}")
        return None


# ================== 抓取评论区 ==================
def scrape_comments(url, driver):
    try:
        print(f"访问目标页面: {url}")
        driver.get(url)
        time.sleep(2 + random.uniform(0, 1))
        wait_for_human_verification(driver)

        # 等待评论区域出现（最多20秒）
        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".Comment-item"))
            )
        except:
            print("  未检测到评论区域，可能页面无评论或需登录")
            return []

        scroll_and_load_more(driver, max_attempts=10)

        comments = []
        seen_comments = set()

        comment_elems = driver.find_elements(By.CSS_SELECTOR, ".Comment-item")
        print(f"找到 {len(comment_elems)} 条评论元素")

        for idx, elem in enumerate(comment_elems):
            data = extract_comment_data(elem, driver)
            if not data:
                continue

            # 去重：使用用户名+内容前50字符+时间
            key = f"{data['username']}_{data['content'][:50]}_{data['time']}"
            if key in seen_comments:
                continue
            seen_comments.add(key)

            comments.append(data)
            print(f"  [{idx+1}] 保留: {data['username']} - {data['content'][:30]}...")

        return comments

    except Exception as e:
        print(f"抓取评论异常: {e}")
        driver.save_screenshot(f"error_comment_{int(time.time())}.png")
        return []


# ================== 主程序 ==================
if __name__ == '__main__':
    os.makedirs(FIXED_USER_DATA_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)

    # 初始化 CSV
    if not os.path.exists(output_csv):
        with open(output_csv, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['用户名', '内容', '发布时间', '点赞数', '是否回复', '回复对象'])

    # 示例目标 URL（支持文章或问题）
    target_urls = [
        "https://zhuanlan.zhihu.com/p/1968824733668708427",
        # "https://www.zhihu.com/question/123456789",
    ]

    driver = None
    try:
        driver = init_driver(CHROMEDRIVER_PATH)

        for i, url in enumerate(target_urls, 1):
            print(f"\n[{i}/{len(target_urls)}] 开始抓取: {url}")

            comments = scrape_comments(url, driver)

            # 写入 CSV
            with open(output_csv, 'a', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                for c in comments:
                    writer.writerow([
                        c["username"],
                        c["content"],
                        c["time"],
                        c["likes"],
                        c["is_reply"],
                        c["reply_to"]
                    ])
            print(f"  保存 {len(comments)} 条评论")

            time.sleep(3 + random.uniform(1, 2))

        print(f"\n✅ 全部完成！结果保存至：{output_csv}")

    except KeyboardInterrupt:
        print("\n⚠️ 用户中断")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if driver:
            try:
                driver.quit()
                print("🌐 浏览器已关闭")
            except Exception as e:
                print(f"❌ 关闭浏览器异常: {e}")