# my-project
data-crawling
import re
import os
import requests
from bs4 import BeautifulSoup
import pandas as pd

class Car_home_class():
    '''汽车之家'''

    def __init__(self, save_path="your/directory/path"):
        self.header = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
            "Referer": "https://car.autohome.com.cn/price/list-15_20-0-0-0-0-0-0-0-0-0-0-0-0-0-0-1.html",
        }
        # 创建保存目录（如果不存在）
        if not os.path.exists(save_path):
            os.makedirs(save_path)
        self.save_path = save_path

    def get_data(self, page=1):
        '''请求接口'''
        url = f"https://car.autohome.com.cn/price/list-15_20-0-0-0-0-0-0-0-0-0-0-0-0-0-0-{page}.html"
        res = requests.get(url=url, headers=self.header).text
        # 返回数据
        if '用户评分' in res:
            return res
        else:
            return ""

    def parse_car_info(self, car_container):
        '''解析单个汽车的信息'''
        car_name = car_container.find('a', {'class': 'font-bold'}).text.strip() if car_container.find('a', {'class': 'font-bold'}) else ''
        user_score = car_container.find('span', {'class': 'score-number'}).text.strip() if car_container.find('span', {'class': 'score-number'}) else ''
        
        # 查找级别信息
        level_element = car_container.find(text=re.compile('级.*别'))
        level = level_element.find_next('span', {'class': 'info-gray'}).text.strip() if level_element else ''
        # 在这里设置断点
        # import pdb; pdb.set_trace()
        
        body_structure = car_container.find(text='车身结构：').find_next('a').text.strip() if car_container.find(text='车身结构：') else ''
        
        engines = [a.text for a in car_container.find_all('a', text=re.compile('^[0-9.]+T$'))]
        engines = ', '.join(engines)
        
        transmissions = [a.text for a in car_container.find_all('a', text=re.compile('^(干式|湿式)双离合$'))]
        transmissions = ', '.join(transmissions)
        
        price = car_container.find('span', {'class': 'lever-price'}).find_next('span', {'class': 'font-arial'}).text.strip() if car_container.find('span', {'class': 'lever-price'}) else ''

        return {
            '车名': car_name,
            '用户评分': user_score,
            '级别': level,
            '车身结构': body_structure,
            '发动机': engines,
            '变速箱': transmissions,
            '指导价': price,
        }

    def data_deal(self, data_text=None):
        '''数据解析'''
        new_list = []
        soup = BeautifulSoup(data_text, 'html.parser')
        car_containers = soup.find_all('div', {'class': 'list-cont'})

        for car_container in car_containers:
            car_info = self.parse_car_info(car_container)
            new_list.append(list(car_info.values()))

        return new_list

    def data_to_csv(self, data_li=None):
        '''数据存储'''
        columns = ["车名", "用户评分", "级别", "车身结构", "发动机", "变速箱", "指导价"]
        df = pd.DataFrame(data_li, columns=columns)
        # 设置文件名
        file_path = os.path.join(self.save_path, "test2.csv")
        df.to_csv(file_path, index=False, encoding='utf-8-sig')

    # def run(self):
    #     # 翻页获取数据
    #     all_list = []
    #     all_list.append(["车名", "用户评分", "级别", "车身结构", "发动机", "变速箱", "指导价"])
    #     # 爬取10页
    #     for page in range(1, 11):
    #         print("当前页数：", page)
    #         data_text = self.get_data(page=page)
    #         out_date = self.data_deal(data_text=data_text)
    #         print("*" * 100)
    #         print(out_date)
    #         all_list += out_date
    #         self.data_to_csv(data_li=all_list)

    def run(self):
        # 翻页获取数据
        all_list = []

        # 爬取10页
        for page in range(1, 11):
            print("当前页数：", page)
            data_text = self.get_data(page=page)
            out_date = self.data_deal(data_text=data_text)
            print("*" * 100)
            print(out_date)
            all_list += out_date  # 直接累加数据，不包含标题行

        # 所有数据收集完毕后再调用一次data_to_csv方法
        self.data_to_csv(data_li=all_list)

if __name__ == '__main__':
    # 请替换这里的路径为你想要保存文件的实际路径
    ddc = Car_home_class(save_path="E:/code")
    ddc.run()
