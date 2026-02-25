import time
import csv
import os
from selenium import webdriver  # type: ignore
from selenium.webdriver.chrome.options import Options  # type: ignore
from selenium.webdriver.common.by import By  # type: ignore
from selenium.webdriver.support.ui import WebDriverWait  # type: ignore
from selenium.webdriver.support import expected_conditions as EC  # type: ignore
from bs4 import BeautifulSoup
from selenium.common.exceptions import TimeoutException  # type: ignore


def setup_driver(headless=True):
    """配置 ChromeDriver"""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless")# 无界面运行,不弹出浏览器界面
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage") # 提高chrome稳定性
    chrome_options.add_argument("--disable-gpu") # 禁用GPU减少资源占用
    chrome_options.add_argument("--window-size=1920,1080") # 设置通用分辨率，减少资源获取不完整的可能性
    # 模拟真实浏览器，绕过基础反爬
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
    # 防止被拦截
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    from webdriver_manager.chrome import ChromeDriverManager  # type: ignore
    from selenium.webdriver.chrome.service import Service  # type: ignore
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            delete navigator.__proto__.webdriver;
            window.chrome = {runtime: {}};
            Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
        '''
    })
    return driver


def crawl_autohome_forum(url, output_file="autohome_posts.csv", max_wait=15):
    # """爬取汽车之家论坛帖子：标题、链接、类型、回帖数、浏览数"""
    driver = setup_driver(headless=True)
    posts = []
    try:
        print(f"正在访问: {url}")
        driver.get(url)

        try:
            wait = WebDriverWait(driver, max_wait)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".post-title a[href^='/bbs/thread/']")))
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".post-basic-info")))
            print("帖子标题和基本信息元素已加载")
        except TimeoutException:
            print("关键元素加载超时，但仍尝试解析页面...")

        # ===== 滚动多次触发懒加载 =====
        for i in range(3):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            print(f"滚动第 {i+1} 次，等待内容加载...")
            time.sleep(2)

        # 获取完整渲染后的 HTML
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')

        # ===== 提取所有标题和基本信息（按顺序匹配）=====
        title_tags = soup.select('.post-title a[href^="/bbs/thread/"]')
        basic_info_tags = soup.select('.post-basic-info')

        print(f"找到 {len(title_tags)} 个标题，{len(basic_info_tags)} 个基本信息块")

        # 以标题数量为准，一一对应
        for i, title_tag in enumerate(title_tags):
            title = title_tag.get_text(strip=True)
            if not title or title in ["退出登录", "登录", ""] or len(title) < 2:
                continue

            href = "https://club.autohome.com.cn" + title_tag['href'].split('#')[0]

            # 判断是否热门（检查标题父级是否有 .tag-fire）
            is_hot = title_tag.find_parent().select_one('span.tag-fire') is not None

            # 提取回帖和浏览
            reply_count = "0"
            view_count = "0"
            if i < len(basic_info_tags):
                basic_info = basic_info_tags[i]

                reply_tag = basic_info.select_one('i.reply')
                if reply_tag:
                    text = reply_tag.get_text(strip=True)
                    reply_count = ''.join(filter(str.isdigit, text)) or "0"

                view_tag = basic_info.select_one('i.view')
                if view_tag:
                    text = view_tag.get_text(strip=True)
                    view_count = ''.join(filter(str.isdigit, text)) or "0"

            # 去重
            if not any(p['url'] == href for p in posts):
                posts.append({
                    "title": title,
                    "url": href,
                    "type": "hot" if is_hot else "normal",
                    "reply_count": reply_count,
                    "view_count": view_count
                })

            print(f"共提取 {len(posts)} 个有效帖子")
            # 新增：只保留 reply_count > 5 的帖子
            filtered_posts = [
                p for p in posts
                if p["reply_count"].isdigit() and int(p["reply_count"]) > 5
            ]

        print(f"共提取 {len(posts)} 个帖子，其中 {len(filtered_posts)} 个回帖数 > 5")

        # 保存到 CSV（自动保存到桌面）
        save_to_csv(filtered_posts, output_file)

    except Exception as e:
        print(f"❌ 爬取失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.quit()
        print("浏览器已关闭")


def save_to_csv(posts, filename):
    """保存结果到 CSV 文件（自动处理路径）"""
    # 如果是相对路径，保存到桌面避免权限问题
    # if not os.path.isabs(filename):
    #     desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    #     filename = os.path.join(desktop, filename)

    # os.makedirs(os.path.dirname(filename), exist_ok=True)
    # with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
    #     writer = csv.DictWriter(f, fieldnames=["title", "url", "type", "reply_count", "view_count"])
    #     writer.writeheader()
    #     writer.writerows(posts)
    # print(f"数据已保存至: {filename}")
    # 固定输出目录（使用原始字符串 r"" 避免 \ 转义问题）
    output_dir = "Z:/03仲启军/python/汽车之家/output"
    
    # 只取文件名部分（防止传入带路径的 filename）
    base_name = os.path.basename(filename)
    
    # 拼接完整路径
    full_path = os.path.join(output_dir, base_name)
    
    # 创建目录（如果不存在）
    os.makedirs(output_dir, exist_ok=True)
    
    # 写入 CSV
    with open(full_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=["title", "url", "type", "reply_count", "view_count"])
        writer.writeheader()
        writer.writerows(posts)
    
    print(f"数据已保存至: {os.path.abspath(full_path)}")


if __name__ == "__main__":
    FORUM_URL = "https://club.autohome.com.cn/bbs/forum-a-100002-1.html?filter=all&sort=post"
    OUTPUT_FILE = "autohome_beijing_posts.csv"
    crawl_autohome_forum(FORUM_URL, OUTPUT_FILE)