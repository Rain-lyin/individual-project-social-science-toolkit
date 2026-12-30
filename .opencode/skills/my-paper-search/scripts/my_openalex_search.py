import argparse  # 导入命令行参数解析模块
import json  # 导入 JSON 解析模块
import os  # 导入操作系统模块，用于读取可选的 API Key
import sys  # 导入系统模块，用于输出错误和返回退出码
import time  # 导入时间模块，用于翻页间隔和失败重试等待
import urllib.error  # 导入 urllib 异常类，用于捕获 HTTP 错误
import urllib.parse  # 导入 URL 编码工具，用于安全拼接查询参数
import urllib.request  # 导入 HTTP 请求工具，用于调用 OpenAlex API
from datetime import datetime  # 导入日期时间类，用于获取当前年份
API_URL = "https://api.openalex.org/works"  # 定义 OpenAlex works 检索端点
DEFAULT_LIMIT = 25  # 定义每页默认返回 25 条记录
LIMIT_MAX = 100  # 定义 OpenAlex 允许的每页最大条数
TIMEOUT = 30  # 定义单次请求的超时时间为 30 秒
RETRIES = 3  # 定义网络失败或限流时的总尝试次数
PAGE_INTERVAL = 0.25  # 定义翻页间隔，避免触发匿名用户每秒 10 次的限制


def build_filter(from_year):  # 定义构造 filter 参数的函数
    if from_year is None:  # 如果用户没有指定起始年份
        return ""  # 返回空字符串，表示不添加过滤条件
    current_year = datetime.now().year  # 获取当前年份
    if from_year < 1 or from_year > current_year:  # 如果起始年份不在合理范围内
        raise ValueError(f"--from-year must be between 1 and {current_year}")  # 抛出参数错误
    return f"from_publication_date:{from_year}-01-01"  # 返回 OpenAlex 的起始发表日期过滤条件


def normalize_doi(doi):  # 定义把 DOI 规范化为小写裸 DOI 的函数
    if not doi:  # 如果没有 DOI
        return "N/A"  # 返回占位符
    doi = doi.lower()  # 把 DOI 转成小写
    for prefix in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/"):  # 遍历常见的 DOI URL 前缀
        if doi.startswith(prefix):  # 如果 DOI 带有该前缀
            doi = doi[len(prefix):]  # 去掉前缀，只保留裸 DOI
            break  # 去掉一个前缀后立即结束循环
    return doi or "N/A"  # 返回处理后的 DOI，空值时用占位符


def fetch_page(query, page, limit, sort, filter_text, api_key):  # 定义请求某一页文献的函数
    params = {  # 用字典组织查询参数
        "search": query,  # 设置检索词；OpenAlex 会在标题、摘要、全文和关键词中匹配
        "per-page": limit,  # 设置每页条数，OpenAlex 使用带连字符的参数名
        "page": page,  # 设置要请求的页码
    }  # 参数字典结束
    if filter_text:  # 如果存在过滤条件
        params["filter"] = filter_text  # 添加 filter 参数
    if sort:  # 如果用户指定了排序
        params["sort"] = sort  # 添加 sort 参数
    url = API_URL + "?" + urllib.parse.urlencode(params)  # 编码参数并拼接成完整 URL
    headers = {"Accept": "application/json", "User-Agent": "my-paper-search/1.2"}  # 设置返回格式和用户代理
    if api_key:  # 如果设置了可选的 API Key
        headers["Authorization"] = f"Bearer {api_key}"  # 用 Bearer 方式携带 Key，提高额度
    last_error = None  # 保存最后一次异常，便于最终报错
    for attempt in range(1, RETRIES + 1):  # 依次尝试第 1 到第 3 次
        try:  # 开始捕获网络和接口异常
            request = urllib.request.Request(url, headers=headers)  # 创建带有请求头的 GET 请求
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # 发起请求并设置超时
                return json.loads(response.read().decode("utf-8"))  # 读取响应并解析成 JSON 字典
        except urllib.error.HTTPError as exc:  # 捕获 HTTP 状态码错误
            last_error = exc  # 记录本次异常
            if exc.code == 429 and attempt < RETRIES:  # 如果是限流且还能重试
                retry_after = exc.headers.get("Retry-After")  # 读取服务端建议的等待秒数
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
    parser = argparse.ArgumentParser(description="Search OpenAlex works and print metadata")  # 创建命令行参数解析器
    parser.add_argument("--query", required=True, help="search terms or OpenAlex boolean query")  # 添加必填的检索词参数
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="results per page, 1-100, default 25")  # 添加每页条数参数
    parser.add_argument("--pages", type=int, default=1, help="number of pages to fetch, default 1")  # 添加页数参数
    parser.add_argument("--from-year", type=int, help="only keep works published in or after this year")  # 添加起始年份参数
    parser.add_argument("--sort", help="sort key, e.g. cited_by_count:desc or publication_date:desc")  # 添加排序参数
    parser.add_argument("--phrase", action="store_true", help="wrap the query in double quotes for phrase matching")  # 添加精确短语开关
    args = parser.parse_args()  # 解析命令行传入的参数
    query = args.query.strip()  # 去掉检索词首尾空白
    if not query:  # 如果检索词为空
        print("Error: --query cannot be empty", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    if args.phrase and not (query.startswith('"') and query.endswith('"')):  # 如果启用短语匹配且尚未带引号
        query = f'"{query}"'  # 用双引号包裹检索词，让 OpenAlex 按短语匹配
    args.query = query  # 把处理后的检索词写回参数，供后续打印和请求使用
    if args.pages < 1:  # 如果页数小于 1
        print("Error: --pages must be at least 1", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    if not 1 <= args.limit <= LIMIT_MAX:  # 如果每页条数超出 OpenAlex 限制
        print(f"Error: --limit must be between 1 and {LIMIT_MAX}", file=sys.stderr)  # 输出参数错误
        return 1  # 返回非零退出码
    try:  # 开始捕获参数构造异常
        filter_text = build_filter(args.from_year)  # 根据起始年份构造过滤条件
    except ValueError as exc:  # 捕获年份范围错误
        print(f"Error: {exc}", file=sys.stderr)  # 输出具体错误原因
        return 1  # 返回非零退出码
    api_key = os.environ.get("OPENALEX_API_KEY")  # 从环境变量读取可选的 API Key
    print(f"Query: {args.query}")  # 打印实际发送给 API 的检索词
    print(f"Filter: {filter_text or 'none'}")  # 打印实际使用的过滤条件
    print(f"Sort: {args.sort or 'relevance (default)'}")  # 打印实际使用的排序方式
    for page in range(1, args.pages + 1):  # 按页码逐页请求
        try:  # 开始捕获请求异常
            data = fetch_page(args.query, page, args.limit, args.sort, filter_text, api_key)  # 请求当前页数据
        except urllib.error.HTTPError as exc:  # 捕获 HTTP 状态码错误
            detail = exc.read().decode("utf-8", errors="replace")  # 读取接口返回的错误详情
            if exc.code == 401:  # 如果是未授权
                print("Error: OpenAlex API key is invalid (401)", file=sys.stderr)  # 提示检查 API Key
            elif exc.code == 403:  # 如果是禁止访问
                print(f"Error: OpenAlex denied the request (403): {detail}", file=sys.stderr)  # 提示 Key 未激活或权限不足
            elif exc.code == 429:  # 如果重试后仍然被限流
                print("Error: OpenAlex rate limit reached (429); retry later", file=sys.stderr)  # 提示稍后重试
            else:  # 如果是其他 HTTP 错误
                print(f"Error: HTTP {exc.code} {detail}", file=sys.stderr)  # 输出状态码和详情
            return 1  # 返回非零退出码
        except (urllib.error.URLError, TimeoutError, OSError) as exc:  # 捕获连接失败和超时
            print(f"Error: network request failed: {exc}", file=sys.stderr)  # 输出网络错误信息
            return 1  # 返回非零退出码
        except RuntimeError as exc:  # 捕获重试耗尽后的异常
            print(f"Error: {exc}", file=sys.stderr)  # 输出最终错误信息
            return 1  # 返回非零退出码
        metadata = data.get("meta") or {}  # 取出响应中的分页元数据
        hits = data.get("results") or []  # 取出响应中的文献数组
        if page == 1:  # 只在第一页打印结果总数
            print(f"Total: {metadata.get('count', 0)}")  # 打印命中总数
        base = (page - 1) * args.limit  # 计算本页第一条记录的全局序号基数
        for offset, hit in enumerate(hits, start=1):  # 遍历本页的每一条文献
            title = hit.get("title") or hit.get("display_name") or "N/A"  # 取出标题，缺失时依次降级
            title = " ".join(str(title).split())  # 把标题内部的换行和多余空格合并成单个空格
            source = (hit.get("primary_location") or {}).get("source") or {}  # 取出来源期刊对象（可能为空）
            doi = normalize_doi(hit.get("doi"))  # 规范化 DOI
            cited = hit.get("cited_by_count")  # 取出被引次数
            cited = cited if cited is not None else "N/A"  # 缺失时用占位符
            openalex_id = str(hit.get("id") or "").rsplit("/", 1)[-1] or "N/A"  # 从 URL 中截取短 OpenAlex ID
            print(f"[{base + offset}] {title}")  # 打印标题
            print(f"    Year: {hit.get('publication_year') or 'N/A'}")  # 打印发表年份
            print(f"    Source: {source.get('display_name') or 'N/A'}")  # 打印期刊或来源名称
            print(f"    DOI: {doi}")  # 打印 DOI
            print(f"    Cited: {cited}")  # 打印被引次数
            print(f"    OpenAlex: {openalex_id}")  # 打印 OpenAlex ID，便于回溯
        if page < args.pages:  # 如果不是最后一页
            time.sleep(PAGE_INTERVAL)  # 等待一小段时间再请求下一页
        if len(hits) < args.limit:  # 如果本页不足设定条数
            break  # 说明没有更多结果，提前结束翻页
    return 0  # 正常结束并返回 0


if __name__ == "__main__":  # 判断脚本是否被直接运行
    sys.exit(main())  # 运行主函数并把返回值作为进程退出码
