import requests

# 网址登录后获取
cookies = {
    'z_c0': '2|1:0|10:1761206639|4:z_c0|92:Mi4xMFhvM0RRQUFBQUJOQVZRUGh2ZU1HaVlBQUFCZ0FsVk5ZUzduYVFDdnZ3MnJfSVBONDZ3QzF1UVpoV2RremljOTJn|690a88808e2cd069c01a57b36dc70b731a028d938a296e11c7097e504e3c53b4',
    '_xsrf': 'qtoJwXpmDYfP9ZI2JO5ypKp34obYzzjf',
}
# 请求体
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.zhihu.com/',
}

# 获取当前用户信息
url = 'https://www.zhihu.com/api/v4/me'
response = requests.get(url, cookies=cookies, headers=headers)

if response.status_code == 200:
    user = response.json()
    print(f"登录成功！用户名：{user['name']}")
else:
    print(f"请求失败，状态码：{response.status_code}")
    print(response.text)