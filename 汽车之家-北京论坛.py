import time
import csv
import os
from selenium import webdriver # type: ignore
from selenium.webdriver.chrome.options import Options # type: ignore
from selenium.webdriver.common.by import By # type: ignore
from selenium.webdriver.support.ui import WebDriverWait # type: ignore
from selenium.webdriver.support import expected_conditions as EC # type: ignore
from bs4 import BeautifulSoup


def setup_driver(headless=True):
    """配置 ChromeDriver"""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless")  # 无界面运行,不弹出浏览器界面
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage") # 提高chrome稳定性
    chrome_options.add_argument("--disable-gpu") # 禁用GPU减少资源占用
    chrome_options.add_argument("--window-size=1920,1080") # 减少资源获取不完整的可能性
    # 模拟真实浏览器，绕过基础反爬
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
    # 防止被拦截
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # 自动管理 driver
    from webdriver_manager.chrome import ChromeDriverManager # type: ignore
    from selenium.webdriver.chrome.service import Service # type: ignore
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    # 隐藏 webdriver 特征（可选）
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            delete navigator.__proto__.webdriver;
            window.chrome = {runtime: {}};
            Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
        '''
    })
    return driver


def crawl_autohome_forum(url, output_file="autohome_posts.csv", max_wait=10):
    """爬取汽车之家论坛帖子标题和链接"""
    driver = setup_driver(headless=True)
    posts = []
    print(f"正在访问: {url}")
    driver.get(url)

    try:

        # 等待帖子列表容器加载
        try:
            WebDriverWait(driver, max_wait).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".post-list .post-basic-info"))
            )
            print("✅ 帖子列表已加载")
        except:
            print("⚠️ 帖子列表加载超时，尝试继续解析...")

        # 滚动到底部（触发懒加载，可选）
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

        # 获取完整渲染后的 HTML
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')

        # 优先提取带 tag-fire 的热门帖
        hot_posts = soup.select('span.tag-fire')
        for fire in hot_posts:
            a_tag = fire.find_next_sibling('a')
            if a_tag and a_tag.get('href', '').startswith('/bbs/thread/'):
                title = a_tag.get_text(strip=True)
                href = "https://club.autohome.com.cn" + a_tag['href'].split('#')[0]

                posts.append({"title": title, "url": href, "type": "hot"})

        # 提取普通帖子（防止漏抓）
        normal_posts = soup.select('.post-list a[href^="/bbs/thread/"]')
        for a_tag in normal_posts:
            title = a_tag.get_text(strip=True)
            if not title or title in ["退出登录", "登录"]:  # 过滤无效文本
                continue
            href = "https://club.autohome.com.cn" + a_tag['href'].split('#')[0]
            # 避免重复
            if not any(p['url'] == href for p in posts):
                posts.append({"title": title, "url": href, "type": "normal"})

        print(f"✅ 共提取 {len(posts)} 个帖子")

        # 保存到 CSV
        save_to_csv(posts, output_file)

    except Exception as e:
        print(f"❌ 爬取失败: {e}")

    finally:
        driver.quit()
        print("浏览器已关闭")


def save_to_csv(posts, filename):
    """保存结果到 CSV 文件"""
    # 固定输出目录
    output_dir = "Z:/03仲启军/python/汽车之家/output"
    # 只保留文件名（防止传入带路径的 filename）
    base_name = os.path.basename(filename)
    # 拼接完整路径
    full_path = os.path.join(output_dir, base_name)
    # 创建目录（exist_ok=True 避免报错）
    os.makedirs(output_dir, exist_ok=True)

    # os.makedirs(os.path.dirname(filename) if os.path.dirname(filename) else '.', exist_ok=True)
    # with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
    #     writer = csv.DictWriter(f, fieldnames=["title", "url", "type"])
    #     writer.writeheader()
    #     writer.writerows(posts)
    # 写入 CSV
    with open(full_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=["title", "url", "type"])
        writer.writeheader()
        writer.writerows(posts)
    # print(f"✅ 数据已保存至: {filename}")
    print(f"✅ 数据已保存至: {os.path.abspath(full_path)}")


if __name__ == "__main__":
    # 汽车之家北京论坛
    FORUM_URL = "https://club.autohome.com.cn/bbs/forum-a-100002-1.html?filter=all&sort=post"
    OUTPUT_FILE = "autohome_beijing_posts.csv"

    crawl_autohome_forum(FORUM_URL, OUTPUT_FILE)