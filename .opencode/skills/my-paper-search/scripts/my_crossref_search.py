import argparse  # 导入命令行参数解析模块
import html  # 导入 HTML 实体解码模块，用于清理标题中的转义字符
import json  # 导入 JSON 解析模块
import os  # 导入操作系统模块，用于读取可选的联系邮箱
import re  # 导入正则模块，用于清理标题中的 XML/HTML 标签
import sys  # 导入系统模块，用于输出错误和返回退出码
import time  # 导入时间模块，用于翻页间隔和失败重试等待
import urllib.error  # 导入 urllib 异常类，用于捕获 HTTP 错误
import urllib.parse  # 导入 URL 编码工具，用于安全拼接查询参数
import urllib.request  # 导入 HTTP 请求工具，用于调用 Crossref API
from datetime import datetime  # 导入日期时间类，用于获取当前年份
API_URL = "https://api.crossref.org/works"  # 定义 Crossref works 检索端点
DEFAULT_LIMIT = 25  # 定义每页默认返回 25 条记录
LIMIT_MAX = 100  # 定义脚本允许的每页最大条数
TIMEOUT = 30  # 定义单次请求的超时时间为 30 秒
RETRIES = 3  # 定义网络失败或限流时的总尝试次数
PAGE_INTERVAL = 0.25  # 定义翻页间隔，保持在公共池每秒 5 次以内
SELECT_FIELDS = "DOI,title,container-title,issued,published-print,published-online,is-referenced-by-count,type,URL,abstract"  # 只请求需要的字段以减小响应体积
FIELD_ALIASES = {  # 定义与其他数据源保持一致的排序别名
    "cited_by_count": "is-referenced-by-count",  # 把被引量别名映射到 Crossref 字段
    "publication_date": "published",  # 把发表日期别名映射到 Crossref 字段
    "publication_year": "published",  # 把发表年份别名映射到 Crossref 字段
    "relevance_score": "relevance",  # 把相关性别名映射到 Crossref 字段
}


def parse_sort(sort_value, order):  # 定义解析排序参数并支持别名的函数
    sort_value = sort_value.strip()  # 去掉排序参数首尾空白
    if ":" in sort_value:  # 如果排序参数自带方向，例如 cited_by_count:desc
        name, direction = sort_value.rsplit(":", 1)  # 从右侧拆出字段名和方向
        if direction.lower() in ("asc", "desc"):  # 只有合法方向才按自带方向处理
            sort_value = name  # 用字段名替换原参数
            order = direction.lower()  # 用参数中的方向覆盖 --order
    sort_value = FIELD_ALIASES.get(sort_value, sort_value)  # 把常见别名转换成 Crossref 字段
    return sort_value, order  # 返回最终排序字段和方向


def build_filter(from_year, work_type):  # 定义构造 filter 参数的函数
    filters = []  # 准备存放过滤条件
    if from_year is not None:  # 如果用户指定了起始年份
        current_year = datetime.now().year  # 获取当前年份
        if from_year < 1 or from_year > current_year:  # 如果年份不在合理范围内
            raise ValueError(f"--from-year must be between 1 and {current_year}")  # 抛出参数错误
        filters.append(f"from-pub-date:{from_year}-01-01")  # 添加起始发表日期过滤条件
    if work_type:  # 如果用户指定了文献类型
        filters.append(f"type:{work_type}")  # 添加类型过滤条件
    return ",".join(filters)  # 用逗号连接多个过滤条件（Crossref 中逗号表示 AND）


def clean_text(value):  # 定义清理标题和来源文本的函数
    if not value:  # 如果值为空
        return "N/A"  # 返回占位符
    text = html.unescape(str(value))  # 解码 &amp; 等 HTML 实体
    text = re.sub(r"<[^>]+>", "", text)  # 去掉 <i>、<sub> 等标签
    text = " ".join(text.split())  # 合并换行和多余空格
    return text or "N/A"  # 空文本时返回占位符


def normalize_doi(doi):  # 定义规范化 DOI 的函数
    if not doi:  # 如果没有 DOI
        return "N/A"  # 返回占位符
    doi = doi.lower()  # 把 DOI 转成小写
    for prefix in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/"):  # 遍历常见的 DOI URL 前缀
        if doi.startswith(prefix):  # 如果 DOI 带有该前缀
            doi = doi[len(prefix):]  # 去掉前缀，只保留裸 DOI
            break  # 去掉一个前缀后结束循环
    return doi or "N/A"  # 返回处理后的 DOI，空值时用占位符


def extract_year(item):  # 定义从多个日期字段中提取年份的函数
    for key in ("issued", "published-print", "published-online", "published", "created"):  # 按优先级遍历日期字段
        date_parts = (item.get(key) or {}).get("date-parts") or []  # 取出 date-parts 数组
        if date_parts and date_parts[0] and date_parts[0][0]:  # 如果存在有效的年份
            return date_parts[0][0]  # 返回第一个年份
    return "N/A"  # 所有日期字段都缺失时返回占位符


def fetch_page(query, field, page, limit, sort, order, filter_text, mailto):  # 定义请求某一页文献的函数
    params = {  # 用字典组织查询参数
        f"query.{field}": query,  # 使用 query.bibliographic 等字段限定检索范围
        "rows": limit,  # 设置每页条数
        "offset": (page - 1) * limit,  # 设置偏移量，从 0 开始
        "select": SELECT_FIELDS,  # 只请求需要的字段
    }  # 参数字典结束
    if filter_text:  # 如果存在过滤条件
        params["filter"] = filter_text  # 添加 filter 参数
    if sort:  # 如果指定了排序字段
        params["sort"] = sort  # 添加排序字段
        params["order"] = order  # 添加排序方向
    if mailto:  # 如果提供了联系邮箱
        params["mailto"] = mailto  # 添加 mailto 参数以进入 polite pool
    url = API_URL + "?" + urllib.parse.urlencode(params)  # 编码参数并拼接成完整 URL
    user_agent = "my-paper-search/1.3"  # 设置基础 User-Agent
    if mailto:  # 如果提供了联系邮箱
        user_agent += f" (mailto:{mailto})"  # 在 User-Agent 中附带联系方式
    headers = {"Accept": "application/json", "User-Agent": user_agent}  # 设置返回格式和用户代理
    last_error = None  # 保存最后一次异常，便于最终报错
    for attempt in range(1, RETRIES + 1):  # 依次尝试第 1 到第 3 次
        try:  # 开始捕获网络和接口异常
            request = urllib.request.Request(url, headers=headers)  # 创建带有请求头的 GET 请求
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # 发起请求并设置超时
                return json.loads(response.read().decode("utf-8"))  # 读取响应并解析成 JSON 字典
        except urllib.error.HTTPError as exc:  # 捕获 HTTP 状态码错误
            last_error = exc  # 记录本次异常
            if exc.code in (429, 503) and attempt < RETRIES:  # 如果是限流或临时不可用且还能重试
                retry_after = exc.headers.get("Retry-After") if exc.headers else None  # 读取服务端建议的等待秒数
                wait = int(retry_after) if retry_after and retry_after.isdigit() else attempt * 2  # 计算退避时间
                time.sleep(max(wait, 1))  # 至少等待 1 秒后重试
                continue  # 进入下一次尝试
            raise  # 其他 HTTP 错误直接抛出
        except (urllib.error.URLError, TimeoutError, OSError) as exc:  # 捕获连接失败和超时
            last_error = exc  # 记录本次异常
            if attempt < RETRIES:  # 如果还能重试
                time.sleep(2 ** (attempt - 1))  # 按 1 秒、2 秒的指数退避等待
    raise RuntimeError(f"network request failed after {RETRIES} attempts: {last_error}")  # 全部失败后抛出明确异常


def main():  # 定义主函数
    parser = argparse.ArgumentParser(description="Search Crossref works and print metadata")  # 创建命令行参数解析器
    parser.add_argument("--query", required=True, help="search terms for Crossref metadata")  # 添加必填的检索词参数
    parser.add_argument("--field", default="bibliographic", choices=("bibliographic", "title", "author", "container-title", "general"), help="Crossref query field, default bibliographic")  # 添加检索字段参数
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="results per page, 1-100, default 25")  # 添加每页条数参数
    parser.add_argument("--pages", type=int, default=1, help="number of pages to fetch, default 1")  # 添加页数参数
    parser.add_argument("--from-year", type=int, help="only keep works published in or after this year")  # 添加起始年份参数
    parser.add_argument("--type", help="work type filter, e.g. journal-article or posted-content")  # 添加文献类型参数
    parser.add_argument("--sort", default="relevance", help="sort field, e.g. relevance or is-referenced-by-count:desc")  # 添加排序参数
    parser.add_argument("--order", default="desc", choices=("asc", "desc"), help="sort direction, default desc")  # 添加排序方向参数
    parser.add_argument("--mailto", help="contact email for the Crossref polite pool")  # 添加联系邮箱参数
    args = parser.parse_args()  # 解析命令行传入的参数
    query = args.query.strip()  # 去掉检索词首尾空白
    if not query:  # 如果检索词为空
        print("Error: --query cannot be empty", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    if args.pages < 1:  # 如果页数小于 1
        print("Error: --pages must be at least 1", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    if not 1 <= args.limit <= LIMIT_MAX:  # 如果每页条数超出脚本限制
        print(f"Error: --limit must be between 1 and {LIMIT_MAX}", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    mailto = (args.mailto or os.environ.get("CROSSREF_MAILTO") or "").strip()  # 优先使用参数，其次读取环境变量
    if mailto and "@" not in mailto:  # 如果提供了邮箱但格式明显不对
        print("Error: --mailto must be a valid email address", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    try:  # 开始捕获参数构造异常
        filter_text = build_filter(args.from_year, args.type)  # 根据年份和类型构造过滤条件
    except ValueError as exc:  # 捕获年份范围错误
        print(f"Error: {exc}", file=sys.stderr)  # 输出具体错误原因
        return 1  # 返回非零退出码
    sort, order = parse_sort(args.sort, args.order)  # 解析排序字段和方向
    print(f"Query: {query}")  # 打印实际发送给 API 的检索词
    print(f"Field: {args.field}")  # 打印检索字段
    print(f"Filter: {filter_text or 'none'}")  # 打印实际使用的过滤条件
    print(f"Sort: {sort} {order}")  # 打印实际使用的排序方式
    print(f"Mailto: {'configured' if mailto else 'none'}")  # 只提示是否配置邮箱，不输出邮箱本身
    for page in range(1, args.pages + 1):  # 按页码逐页请求
        try:  # 开始捕获请求异常
            data = fetch_page(query, args.field, page, args.limit, sort, order, filter_text, mailto)  # 请求当前页数据
        except urllib.error.HTTPError as exc:  # 捕获 HTTP 状态码错误
            detail = exc.read().decode("utf-8", errors="replace")  # 读取接口返回的错误详情
            if exc.code == 400:  # 如果是参数错误
                print(f"Error: Crossref rejected the query (400): {detail}", file=sys.stderr)  # 提示检查 filter/sort/query
            elif exc.code == 429:  # 如果重试后仍然被限流
                print("Error: Crossref rate limit reached (429); retry later or set --mailto", file=sys.stderr)  # 提示稍后重试
            elif exc.code == 503:  # 如果服务临时不可用
                print("Error: Crossref service unavailable (503); retry later", file=sys.stderr)  # 提示稍后重试
            else:  # 如果是其他 HTTP 错误
                print(f"Error: HTTP {exc.code} {detail}", file=sys.stderr)  # 输出状态码和详情
            return 1  # 返回非零退出码
        except (urllib.error.URLError, TimeoutError, OSError) as exc:  # 捕获连接失败和超时
            print(f"Error: network request failed: {exc}", file=sys.stderr)  # 输出网络错误信息
            return 1  # 返回非零退出码
        except RuntimeError as exc:  # 捕获重试耗尽后的异常
            print(f"Error: {exc}", file=sys.stderr)  # 输出最终错误信息
            return 1  # 返回非零退出码
        message = data.get("message") or {}  # 取出响应中的 message 对象
        items = message.get("items") or []  # 取出文献数组
        if data.get("status") != "ok":  # 如果接口状态不是 ok
            print(f"Error: unexpected Crossref status: {data.get('status')}", file=sys.stderr)  # 输出异常状态
            return 1  # 返回非零退出码
        if page == 1:  # 只在第一页打印结果总数
            print(f"Total: {message.get('total-results', 0)}")  # 打印命中总数
        base = (page - 1) * args.limit  # 计算本页第一条记录的全局序号基数
        for offset, item in enumerate(items, start=1):  # 遍历本页的每一条文献
            titles = item.get("title") or []  # 取出标题数组
            containers = item.get("container-title") or []  # 取出来源标题数组
            title = clean_text(titles[0] if titles else "")  # 清理标题
            source = clean_text(containers[0] if containers else "")  # 清理来源
            cited = item.get("is-referenced-by-count")  # 取出 Crossref 被引次数
            cited = cited if cited is not None else "N/A"  # 缺失时用占位符
            print(f"[{base + offset}] {title}")  # 打印标题
            print(f"    Year: {extract_year(item)}")  # 打印发表年份
            print(f"    Source: {source}")  # 打印期刊或来源名称
            print(f"    DOI: {normalize_doi(item.get('DOI'))}")  # 打印规范化 DOI
            print(f"    Cited: {cited}")  # 打印被引次数
            print(f"    Type: {clean_text(item.get('type'))}")  # 打印文献类型
        if page < args.pages:  # 如果不是最后一页
            time.sleep(PAGE_INTERVAL)  # 等待一小段时间再请求下一页
        if len(items) < args.limit:  # 如果本页不足设定条数
            break  # 说明没有更多结果，提前结束翻页
    return 0  # 正常结束并返回 0


if __name__ == "__main__":  # 判断脚本是否被直接运行
    sys.exit(main())  # 运行主函数并把返回值作为进程退出码
