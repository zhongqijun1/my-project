# autohome_koubei_spider.py
import requests
import time
import pandas as pd
import json
from bs4 import BeautifulSoup

# ===== 配置参数 =====
SPEC_ID = 100002          # 地域（北京 示例）
MAX_PAGES = 3             # 爬取前3页
DELAY = 1.5               # 请求间隔（秒）
page = 1

# ===== 请求头（模拟浏览器）=====
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    # "Referer": f"https://k.autohome.com.cn/spec/{SPEC_ID}/",
    # "Accept": "application/json"
}

url = f"https://club.autohome.com.cn/bbs/forum-a-{SPEC_ID}-{page}.html?filter=all&sort=post#pvareaid=6830279"

response = requests.get(url, headers=headers)
print(response)
soup = BeautifulSoup(response.text, 'html.parser')
# 假设第一个无 class 的 a 就是标题
title_link = soup.select_one('a:not([class])')
print(soup)
if title_link:
    title = title_link.get_text(strip=True)
    href = title_link['href']
    print("标题:", title)
    print("链接:", href)

# ===== 存储结果 =====
# all_comments = []

# # ===== 循环爬取多页 =====
# for page in range(1, MAX_PAGES + 1):
#     print(f"正在爬取第 {page} 页...")

#     # 构造 API URL
#     url = f"https://club.autohome.com.cn/bbs/forum-a-{SPEC_ID}-{page}.html?filter=jing&sort=post#pvareaid=6830280"

#     try:
#         response = requests.get(url, headers=HEADERS, timeout=10)
#         response.raise_for_status()  # 检查 HTTP 错误

#         data = response.json()

#         # 提取评论列表
#         comments = data.get("result", {}).get("list", [])
#         if not comments:
#             print("⚠️ 本页无数据，可能已到底或接口变更")
#             break

#         # 遍历每条评论，提取目标字段
#         for comment in comments:
#             all_comments.append({
#                 "title": comment.get("title", "").strip(),
#                 "score": comment.get("score", 0),
#                 "date": comment.get("createdate", ""),
#                 "mileage": comment.get("mileage", ""),
#                 "author": comment.get("authorname", ""),
#                 "content_preview": (comment.get("content", "")[:100] + "...") if len(comment.get("content", "")) > 100 else comment.get("content", "")
#             })

#         print(f"✅ 成功获取 {len(comments)} 条评论")
#         time.sleep(DELAY)  # 礼貌等待，避免被封

#     except requests.exceptions.RequestException as e:
#         print(f"❌ 请求失败: {e}")
#         break
#     except json.JSONDecodeError:
#         print("❌ 返回数据不是 JSON，可能被反爬")
#         break

# # ===== 保存数据 =====
# if all_comments:
#     df = pd.DataFrame(all_comments)
#     filename = f"autohome_koubei_spec{SPEC_ID}.csv"
#     df.to_csv(filename, index=False, encoding="utf_8_sig")  # utf_8_sig 支持 Excel 中文
#     print(f"\n🎉 共爬取 {len(all_comments)} 条评论，已保存至 {filename}")
# else:
#     print("❌ 未获取到任何数据")