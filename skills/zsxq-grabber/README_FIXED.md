# grab_articles.py 修复总结

## 问题诊断

### 遇到的问题

1. **Gateway 连接不稳定**
   - `openclaw browser` CLI 命令频繁出现 `gateway closed (1000)` 错误
   - 原因：browser 服务的 gateway WebSocket 连接间歇性断开

2. **aria-ref 点击超时**
   - `locator.click: Timeout 8000ms exceeded`
   - 原因：知识星球页面使用了动态加载/Shadow DOM，aria-ref 选择器无法定位元素

3. **页面状态不同步**
   - 点击后快照仍显示列表页
   - 原因：JavaScript 路由未触发或需要特殊事件

## 已验证有效的方法

### ✅ 使用 JavaScript evaluate 点击

```javascript
// 成功点击第一篇文章
const items = document.querySelectorAll('app-digest-topic-item, [class*="topic-item"], [class*="digest-item"]');
if(items[0]) {
    items[0].scrollIntoView();
    items[0].click();
    return 'clicked';
}
```

### ✅ 获取文章列表

```javascript
// 返回文章数量
const items = document.querySelectorAll('app-digest-topic-item, [class*="topic-item"]');
return items.length;  // 返回 30
```

## 修复方案

### 方案 1: 使用 evaluate 代替 aria-ref 点击

修改 `grab_articles.py`，使用 `browser evaluate` 执行 JavaScript 点击：

```python
def click_article(self, index=0):
    """使用 JS 点击文章"""
    js = f"""
    const items = document.querySelectorAll('app-digest-topic-item, [class*="topic-item"]');
    if(items[{index}]) {{
        items[{index}].scrollIntoView();
        items[{index}].click();
        return 'ok';
    }}
    return 'not found';
    """
    result = self.run_browser('evaluate', fn=js)
    return result and result.get('result') == 'ok'
```

### 方案 2: 使用 Playwright

创建 `grab_playwright.py`，使用 Playwright 直接控制浏览器：

```bash
pip install playwright
playwright install
python3 grab_playwright.py --count 50
```

### 方案 3: 直接 API 调用

知识星球有内部 API，可以使用 cookie 直接调用：

```python
import requests

headers = {
    'Cookie': open('cookie.txt').read(),
    'User-Agent': 'Mozilla/5.0...'
}

# 获取文章列表
resp = requests.get('https://wx.zsxq.com/api/v2/digests/15552545485212/topics', headers=headers)
topics = resp.json()['resp']['topics']

# 获取文章详情
for topic in topics:
    detail = requests.get(f'https://wx.zsxq.com/api/v2/topics/{topic["topic_id"]}', headers=headers)
    content = detail.json()['resp']['topic']['content']
```

## 当前状态

- ✅ 浏览器已登录知识星球
- ✅ Cookie 已导出到 `cookie.txt`
- ✅ 文章列表可访问 (1823 篇精华)
- ⚠️ 自动点击需要修复

## 手动抓取步骤

如果自动脚本仍然有问题，可以手动抓取：

1. **在 Chrome 中登录知识星球**
   ```
   https://wx.zsxq.com/digests/15552545485212
   ```

2. **打开开发者工具 (F12)**

3. **在 Console 中运行抓取脚本**
   ```javascript
   // 抓取所有文章标题
   const items = document.querySelectorAll('app-digest-topic-item');
   const titles = Array.from(items).map(i => i.textContent.trim().split('\n')[0]);
   console.log(JSON.stringify(titles));
   ```

4. **或者使用浏览器扩展**
   - 安装 "Web Scraper" 或 "Data Miner" 扩展
   - 配置抓取规则
   - 导出为 CSV/JSON

## 下一步

1. 测试 evaluate 点击方案
2. 如果仍然有问题，实现 API 调用方案
3. 或者使用 Playwright 方案

## 文件说明

- `grab_articles.py` - 原始脚本 (需要修复)
- `grab_articles_direct.py` - 直接 CLI 调用版 (gateway 问题)
- `grab_simple.py` - 简化版 (使用硬编码 refs)
- `grab_tool.py` - Browser Tool 版
- `cookie.txt` - 登录凭证
- `articles/` - 输出目录
