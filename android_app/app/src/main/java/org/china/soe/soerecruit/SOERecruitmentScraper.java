package org.china.soe.soerecruit;

import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONTokener;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.select.Elements;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Date;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

public class SOERecruitmentScraper {

    public interface ProgressCallback {
        void onProgress(int done, int total, String sourceName, int totalCount);
    }

    private static final String USER_AGENT =
            "Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 " +
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36";

    private static final List<String> RECRUIT_KEYWORDS = Arrays.asList(
            "招聘", "招考", "招录", "校招", "社招", "校园招聘", "社会招聘",
            "秋招", "春招", "补录", "引进", "选聘", "公招", "岗位", "人才",
            "公告", "启事", "拟录用", "公示", "毕业生", "实习", "竞聘", "招才引智"
    );

    private static final Set<String> IGNORE_TEXTS = new HashSet<>(Arrays.asList(
            "首页", "登录", "注册", "联系我们", "关于我们", "网站地图",
            "隐私政策", "版权声明", "更多", "查看更多", "上一页", "下一页", "返回"
    ));

    private static final String[] SHAANXI_CITIES = {
            "西安", "宝鸡", "榆林", "延安", "咸阳", "渭南", "汉中", "安康", "商洛", "铜川"
    };

    private static final Pattern DATE_PATTERN = Pattern.compile(
            "(20[2-3]\\d)\\s*[-./年]\\s*(0?[1-9]|1[0-2])\\s*[-./月]\\s*(0?[1-9]|[12]\\d|3[01])"
    );
    private static final Pattern URL_DATE_PATTERN = Pattern.compile(
            "20([2-3]\\d)(0[1-9]|1[0-2])(0[1-9]|[12]\\d|3[01])"
    );
    private static final Pattern COMPANY_PREFIX_PATTERN = Pattern.compile(
            "^([\\u4e00-\\u9fa5A-Za-z0-9（）()]{2,26}?(?:集团|公司|银行|电网|铁路|烟草|局|院|中心|控股|有限|研究|出版社|机场))"
    );
    private static final Pattern META_CHARSET_PATTERN = Pattern.compile(
            "charset\\s*=\\s*[\"']?([A-Za-z0-9_-]+)", Pattern.CASE_INSENSITIVE
    );

    private final int timeoutMs;
    private final int maxWorkers;
    private final SSLSocketFactory trustAllSslFactory;
    private final HostnameVerifier trustAllHostVerifier;

    public SOERecruitmentScraper(int timeoutSeconds, int maxWorkers) {
        this.timeoutMs = timeoutSeconds * 1000;
        this.maxWorkers = maxWorkers;
        this.trustAllSslFactory = createTrustAllSslSocketFactory();
        this.trustAllHostVerifier = (hostname, session) -> true;
    }

    private static SSLSocketFactory createTrustAllSslSocketFactory() {
        try {
            TrustManager[] trustAll = new TrustManager[]{
                    new X509TrustManager() {
                        @Override
                        public void checkClientTrusted(X509Certificate[] chain, String authType) {
                        }

                        @Override
                        public void checkServerTrusted(X509Certificate[] chain, String authType) {
                        }

                        @Override
                        public X509Certificate[] getAcceptedIssuers() {
                            return new X509Certificate[0];
                        }
                    }
            };
            SSLContext sc = SSLContext.getInstance("TLS");
            sc.init(null, trustAll, new SecureRandom());
            return sc.getSocketFactory();
        } catch (Exception e) {
            return null;
        }
    }

    private static class HttpResponseData {
        final int code;
        final String contentType;
        final String body;
        final String finalUrl;

        HttpResponseData(int code, String contentType, String body, String finalUrl) {
            this.code = code;
            this.contentType = contentType;
            this.body = body;
            this.finalUrl = finalUrl;
        }
    }

    private HttpResponseData httpGet(String urlStr) throws Exception {
        return executeHttp("GET", urlStr, null);
    }

    private HttpResponseData httpPostJson(String urlStr, String jsonBody) throws Exception {
        return executeHttp("POST", urlStr, jsonBody);
    }

    private HttpResponseData executeHttp(String method, String urlStr, String jsonBody) throws Exception {
        String currentUrl = urlStr;
        for (int redirect = 0; redirect < 4; redirect++) {
            HttpURLConnection conn = (HttpURLConnection) new URL(currentUrl).openConnection();
            if (conn instanceof HttpsURLConnection) {
                HttpsURLConnection https = (HttpsURLConnection) conn;
                if (trustAllSslFactory != null) https.setSSLSocketFactory(trustAllSslFactory);
                https.setHostnameVerifier(trustAllHostVerifier);
            }
            conn.setRequestMethod(method);
            conn.setConnectTimeout(timeoutMs);
            conn.setReadTimeout(timeoutMs);
            conn.setInstanceFollowRedirects(false);
            conn.setRequestProperty("User-Agent", USER_AGENT);
            conn.setRequestProperty("Accept", "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8");
            conn.setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9");

            if ("POST".equals(method) && jsonBody != null) {
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                try (OutputStream os = conn.getOutputStream()) {
                    os.write(jsonBody.getBytes(StandardCharsets.UTF_8));
                }
            }

            int code = conn.getResponseCode();
            if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                String loc = conn.getHeaderField("Location");
                conn.disconnect();
                if (loc == null || loc.isEmpty()) break;
                currentUrl = new URL(new URL(currentUrl), loc).toString();
                continue;
            }

            String contentType = conn.getContentType() == null ? "" : conn.getContentType();
            InputStream stream = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
            byte[] raw = readAllBytes(stream);
            conn.disconnect();

            String charsetName = detectCharset(contentType, raw);
            String body = new String(raw, Charset.forName(charsetName));
            return new HttpResponseData(code, contentType, body, currentUrl);
        }
        return new HttpResponseData(0, "", "", currentUrl);
    }

    private static byte[] readAllBytes(InputStream is) throws Exception {
        if (is == null) return new byte[0];
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] data = new byte[8192];
        int n;
        int total = 0;
        while ((n = is.read(data)) != -1) {
            buffer.write(data, 0, n);
            total += n;
            if (total > 2 * 1024 * 1024) break;
        }
        return buffer.toByteArray();
    }

    private static String detectCharset(String contentType, byte[] raw) {
        Matcher m = META_CHARSET_PATTERN.matcher(contentType);
        if (m.find()) {
            String cs = normalizeCharsetName(m.group(1));
            if (cs != null) return cs;
        }
        int headLen = Math.min(raw.length, 2048);
        String headAscii = new String(raw, 0, headLen, StandardCharsets.ISO_8859_1);
        Matcher hm = META_CHARSET_PATTERN.matcher(headAscii);
        if (hm.find()) {
            String cs = normalizeCharsetName(hm.group(1));
            if (cs != null) return cs;
        }
        if (looksLikeUtf8(raw)) {
            return "UTF-8";
        }
        try {
            if (Charset.isSupported("GB18030")) return "GB18030";
        } catch (Exception ignored) {
        }
        return "UTF-8";
    }

    private static String normalizeCharsetName(String rawName) {
        if (rawName == null) return null;
        String lower = rawName.trim().toLowerCase(Locale.ROOT);
        if (lower.equals("gb2312") || lower.equals("gbk") || lower.equals("gb18030")) {
            return Charset.isSupported("GB18030") ? "GB18030" : "GBK";
        }
        try {
            if (Charset.isSupported(rawName.trim())) return rawName.trim();
        } catch (Exception ignored) {
        }
        return null;
    }

    private static boolean looksLikeUtf8(byte[] bytes) {
        int i = 0;
        int len = Math.min(bytes.length, 4096);
        while (i < len) {
            int b = bytes[i] & 0xFF;
            if (b <= 0x7F) {
                i++;
            } else if ((b & 0xE0) == 0xC0) {
                if (i + 1 >= len) break;
                if ((bytes[i + 1] & 0xC0) != 0x80) return false;
                i += 2;
            } else if ((b & 0xF0) == 0xE0) {
                if (i + 2 >= len) break;
                if ((bytes[i + 1] & 0xC0) != 0x80 || (bytes[i + 2] & 0xC0) != 0x80) return false;
                i += 3;
            } else if ((b & 0xF8) == 0xF0) {
                if (i + 3 >= len) break;
                if ((bytes[i + 1] & 0xC0) != 0x80 || (bytes[i + 2] & 0xC0) != 0x80 || (bytes[i + 3] & 0xC0) != 0x80)
                    return false;
                i += 4;
            } else {
                return false;
            }
        }
        return true;
    }

    private static String nowTimestamp() {
        return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.CHINA).format(new Date());
    }

    private static String todayDate() {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.CHINA).format(new Date());
    }

    private static String normalizeDate(String rawText) {
        if (rawText == null || rawText.isEmpty()) return null;
        Matcher m = DATE_PATTERN.matcher(rawText);
        if (m.find()) {
            int y = Integer.parseInt(m.group(1));
            int mo = Integer.parseInt(m.group(2));
            int d = Integer.parseInt(m.group(3));
            return String.format(Locale.US, "%04d-%02d-%02d", y, mo, d);
        }
        Matcher um = URL_DATE_PATTERN.matcher(rawText);
        if (um.find()) {
            return "20" + um.group(1) + "-" + um.group(2) + "-" + um.group(3);
        }
        return null;
    }

    private static String extractCompanyFromTitle(String title, String fallback) {
        String cleaned = title.trim()
                .replaceAll("^[\\[【(（].*?[\\]】)）]\\s*", "")
                .replaceAll("^20\\d{2}(?:年|年度|届)?", "")
                .trim();
        Matcher m = COMPANY_PREFIX_PATTERN.matcher(cleaned);
        return m.find() ? m.group(1) : fallback;
    }

    private static boolean containsRecruitKeyword(String text) {
        for (String kw : RECRUIT_KEYWORDS) {
            if (text.contains(kw)) return true;
        }
        return false;
    }

    private static String resolveUrl(String baseUrl, String href) {
        try {
            return new URL(new URL(baseUrl), href).toString();
        } catch (Exception e) {
            return href;
        }
    }

    public List<Models.JobAnnouncement> fetchSingleOfficialSite(Models.SiteInfo site) {
        List<Models.JobAnnouncement> results = new ArrayList<>();
        Set<String> seenUrls = new HashSet<>();
        String nowStr = nowTimestamp();
        String todayStr = todayDate();
        String region = (site.region == null || site.region.isEmpty()) ? "陕西" : site.region;

        try {
            HttpResponseData resp = httpGet(site.url);
            String trimmed = resp.body.trim();
            if (resp.contentType.contains("application/json") || trimmed.startsWith("{")) {
                try {
                    Object parsed = new JSONTokener(trimmed).nextValue();
                    results.addAll(parseOfficialJson(parsed, site.company, region, resp.finalUrl, nowStr, todayStr));
                    return results;
                } catch (Exception ignored) {
                }
            }

            Document doc = Jsoup.parse(resp.body, resp.finalUrl);
            String lowerUrl = resp.finalUrl.toLowerCase(Locale.ROOT);
            boolean urlLooksLikeRecruit = lowerUrl.contains("job") || lowerUrl.contains("zp") ||
                    lowerUrl.contains("hr") || lowerUrl.contains("career") || lowerUrl.contains("recruit") ||
                    lowerUrl.contains("zhaopin") || lowerUrl.contains("sxgzw") || lowerUrl.contains("changanjoin") ||
                    lowerUrl.contains("pzhl") || lowerUrl.contains("xygyzb");

            for (Element a : doc.select("a[href]")) {
                String href = a.attr("href").trim();
                if (href.isEmpty() || href.startsWith("javascript:") || href.startsWith("#") || href.startsWith("mailto:")) {
                    continue;
                }
                String rawTitle = a.hasAttr("title") && !a.attr("title").trim().isEmpty()
                        ? a.attr("title") : a.text();
                String title = rawTitle.replaceAll("\\s+", " ").trim();
                if (title.length() < 6 || title.length() > 120 || IGNORE_TEXTS.contains(title)) {
                    continue;
                }

                Element parent = findParentContainer(a);
                String containerText = parent != null ? parent.text().replaceAll("\\s+", " ").trim() : title;

                boolean isRecruit = containsRecruitKeyword(title) || (urlLooksLikeRecruit && title.length() >= 8);
                if (!isRecruit) continue;

                String fullUrl = resolveUrl(resp.finalUrl, href);
                if (!seenUrls.add(fullUrl)) continue;

                String pubDate = normalizeDate(containerText);
                if (pubDate == null) pubDate = normalizeDate(fullUrl);
                if (pubDate == null) pubDate = todayStr;

                String shortComp = site.company.replaceAll("[（(].*?[)）]", "");
                String prefix = shortComp.length() >= 3 ? shortComp.substring(0, 3) : shortComp;
                String displayTitle = (!prefix.isEmpty() && title.contains(prefix))
                        ? title : ("【" + shortComp + "】" + title);
                String containerSnippet = containerText.length() > 240 ? containerText.substring(0, 240) : containerText;
                String summary = "来源渠道：" + site.company + "官方网站直连\n" +
                        "公告标题：" + title + "\n" +
                        "发布时间：" + pubDate + " | 地区：" + region + "\n" +
                        "官网地址：" + fullUrl + "\n" +
                        "摘要信息：" + containerSnippet;

                results.add(new Models.JobAnnouncement(
                        "企业官网", site.company, displayTitle, pubDate, region, fullUrl, summary, nowStr
                ));
            }
        } catch (Exception ignored) {
        }
        return results;
    }

    private static Element findParentContainer(Element el) {
        Element cur = el.parent();
        while (cur != null) {
            String tag = cur.tagName().toLowerCase(Locale.ROOT);
            if ("li".equals(tag) || "tr".equals(tag) || "article".equals(tag) || "dl".equals(tag) || "div".equals(tag)) {
                return cur;
            }
            cur = cur.parent();
        }
        return null;
    }

    private List<Models.JobAnnouncement> parseOfficialJson(
            Object node, String company, String region, String baseUrl, String nowStr, String todayStr) {
        List<Models.JobAnnouncement> items = new ArrayList<>();
        walkJsonNode(node, company, region, baseUrl, nowStr, todayStr, items);
        return items;
    }

    private void walkJsonNode(
            Object node, String company, String region, String baseUrl, String nowStr, String todayStr,
            List<Models.JobAnnouncement> out) {
        if (node instanceof JSONArray) {
            JSONArray arr = (JSONArray) node;
            for (int i = 0; i < arr.length(); i++) {
                walkJsonNode(arr.opt(i), company, region, baseUrl, nowStr, todayStr, out);
            }
        } else if (node instanceof JSONObject) {
            JSONObject obj = (JSONObject) node;
            String title = firstNonEmpty(obj, "title", "noticeTitle", "jobName", "positionName", "name");
            if (title != null && title.trim().length() >= 5) {
                String cleanTitle = title.trim();
                String rawDate = firstNonEmpty(obj, "publishTime", "publishDate", "createTime", "releaseDate");
                String pubDate = normalizeDate(rawDate);
                if (pubDate == null) pubDate = todayStr;

                String itemId = firstNonEmpty(obj, "id", "noticeId", "jobId");
                String link = firstNonEmpty(obj, "url", "detailUrl");
                if (link == null || link.isEmpty()) {
                    link = (itemId != null && !itemId.isEmpty())
                            ? (baseUrl.replaceAll("/+$", "") + "#" + itemId) : baseUrl;
                }
                String fullUrl = resolveUrl(baseUrl, link);
                String desc = firstNonEmpty(obj, "summary", "content", "requirement");
                if (desc == null || desc.isEmpty()) {
                    desc = "请点击查看企业官网完整招聘公告及岗位要求。";
                }
                desc = desc.replaceAll("<[^>]+>", "");
                if (desc.length() > 400) desc = desc.substring(0, 400);

                String prefix = company.length() >= 3 ? company.substring(0, 3) : company;
                String displayTitle = cleanTitle.contains(prefix) ? cleanTitle : ("【" + company + "】" + cleanTitle);
                String loc = firstNonEmpty(obj, "city", "workPlace");
                if (loc == null || loc.isEmpty()) loc = region;

                out.add(new Models.JobAnnouncement(
                        "企业官网", company, displayTitle, pubDate, loc, fullUrl, desc, nowStr
                ));
            } else {
                Iterator<String> keys = obj.keys();
                while (keys.hasNext()) {
                    Object val = obj.opt(keys.next());
                    if (val instanceof JSONArray || val instanceof JSONObject) {
                        walkJsonNode(val, company, region, baseUrl, nowStr, todayStr, out);
                    }
                }
            }
        }
    }

    private static String firstNonEmpty(JSONObject obj, String... keys) {
        for (String k : keys) {
            Object v = obj.opt(k);
            if (v != null && v != JSONObject.NULL) {
                String s = String.valueOf(v).trim();
                if (!s.isEmpty() && !"null".equalsIgnoreCase(s)) return s;
            }
        }
        return null;
    }

    public List<Models.JobAnnouncement> fetchShaanxiSoeSpecialFeed() {
        String[] urls = {
                "https://m.xa.bendibao.com/job/guoqizhaopin/",
                "https://m.xa.bendibao.com/job/guoqizhaopin/list2.htm",
                "https://m.xa.bendibao.com/job/guoqizhaopin/list3.htm"
        };
        List<Models.JobAnnouncement> results = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        String nowStr = nowTimestamp();
        String todayStr = todayDate();

        for (String pageUrl : urls) {
            try {
                HttpResponseData resp = httpGet(pageUrl);
                Document doc = Jsoup.parse(resp.body, resp.finalUrl);
                for (Element a : doc.select("a[href]")) {
                    String title = a.text().replaceAll("\\s+", " ").trim();
                    if (title.length() < 8 || !containsRecruitKeyword(title)) continue;
                    String fullUrl = resolveUrl(resp.finalUrl, a.attr("href").trim());
                    if (!seen.add(fullUrl)) continue;

                    Element parent = findParentContainer(a);
                    String parentText = parent != null ? parent.text() : title;
                    String pubDate = normalizeDate(parentText);
                    if (pubDate == null) pubDate = normalizeDate(fullUrl);
                    if (pubDate == null) pubDate = todayStr;

                    String company = extractCompanyFromTitle(title, "陕西央国企");
                    String regionLabel = "陕西";
                    for (String city : SHAANXI_CITIES) {
                        if (title.contains(city)) {
                            regionLabel = "陕西" + city;
                            break;
                        }
                    }

                    results.add(new Models.JobAnnouncement(
                            "陕西央国企汇总", company, title, pubDate, regionLabel, fullUrl,
                            "陕西央国企招聘公告 | 企业：" + company + "\n标题：" + title + "\n发布日期：" + pubDate,
                            nowStr
                    ));
                }
            } catch (Exception ignored) {
            }
        }
        return results;
    }

    public List<Models.JobAnnouncement> fetchSasacAnnouncements() {
        String baseUrl = "http://www.sasac.gov.cn/n2588035/n2588325/n2588350/index.html";
        List<Models.JobAnnouncement> results = new ArrayList<>();
        String nowStr = nowTimestamp();
        String todayStr = todayDate();

        try {
            HttpResponseData resp = httpGet(baseUrl);
            Document doc = Jsoup.parse(resp.body, resp.finalUrl);
            for (Element li : doc.select("li")) {
                Element a = li.selectFirst("a[href]");
                if (a == null) continue;
                String title = a.text().trim();
                if (title.length() < 6 || !containsRecruitKeyword(title)) continue;

                String fullUrl = resolveUrl(resp.finalUrl, a.attr("href").trim());
                String dateStr = normalizeDate(li.text());
                if (dateStr == null) dateStr = normalizeDate(fullUrl);
                if (dateStr == null) dateStr = todayStr;

                String company = extractCompanyFromTitle(title, "中央企业");
                boolean isShaanxi = title.contains("陕西") || title.contains("西安")
                        || title.contains("宝鸡") || title.contains("榆林") || title.contains("延安");
                results.add(new Models.JobAnnouncement(
                        "国务院国资委", company, title, dateStr, isShaanxi ? "陕西" : "全国", fullUrl,
                        "来源：国务院国资委央企招聘公告专栏 | 招聘企业：" + company + "\n标题：" + title,
                        nowStr
                ));
            }
        } catch (Exception ignored) {
        }
        return results;
    }

    public List<Models.JobAnnouncement> fetchIguopinJobs(String keyword, int page, int pageSize) {
        String apiUrl = "https://www.iguopin.com/api/jobs/v1/list";
        List<Models.JobAnnouncement> results = new ArrayList<>();
        String nowStr = nowTimestamp();
        String todayStr = todayDate();

        try {
            JSONObject payload = new JSONObject();
            payload.put("page", page);
            payload.put("page_size", pageSize);
            payload.put("keyword", keyword);
            payload.put("nature", new JSONArray(Arrays.asList("国企", "央企")));
            payload.put("sort", "publish_time_desc");

            HttpResponseData resp = httpPostJson(apiUrl, payload.toString());
            if (resp.code == 200) {
                JSONObject data = new JSONObject(resp.body);
                JSONArray jobList = null;
                if (data.optJSONObject("data") != null) {
                    jobList = data.optJSONObject("data").optJSONArray("list");
                }
                if (jobList == null && data.optJSONObject("result") != null) {
                    jobList = data.optJSONObject("result").optJSONArray("records");
                }
                if (jobList != null) {
                    for (int i = 0; i < jobList.length(); i++) {
                        JSONObject item = jobList.optJSONObject(i);
                        if (item == null) continue;
                        String jobId = firstNonEmpty(item, "job_id", "id");
                        if (jobId == null) jobId = "";
                        String title = firstNonEmpty(item, "job_name", "title");
                        if (title == null) title = "国企招聘岗位";
                        String company = firstNonEmpty(item, "company_name");
                        if (company == null) company = "国企单位";
                        String region = firstNonEmpty(item, "area_name", "city_name");
                        if (region == null) region = keyword.isEmpty() ? "全国" : ("陕西" + keyword);

                        String pubDate = normalizeDate(firstNonEmpty(item, "publish_time", "updated_at"));
                        if (pubDate == null) pubDate = todayStr;

                        String salary = firstNonEmpty(item, "salary_range");
                        if (salary == null) salary = "薪资面议";
                        String edu = firstNonEmpty(item, "education_name");
                        if (edu == null) edu = "学历不限";
                        String detailUrl = firstNonEmpty(item, "detail_url");
                        if (detailUrl == null) {
                            detailUrl = "https://www.iguopin.com/job/detail?id=" + jobId;
                        }
                        String desc = firstNonEmpty(item, "description");
                        if (desc == null) desc = "请点击打开原网页查看完整公告与网申入口。";

                        String summary = "招聘单位：" + company + "\n" +
                                "岗位名称：" + title + "\n" +
                                "工作地区：" + region + " | 学历要求：" + edu + " | 薪资待遇：" + salary + "\n" +
                                "岗位职责与要求：" + desc;

                        results.add(new Models.JobAnnouncement(
                                "国聘网", company, company + " - " + title, pubDate, region, detailUrl, summary, nowStr
                        ));
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return results;
    }

    public Models.DetailResult fetchAnnouncementDetail(String url) {
        List<String> applyLinks = new ArrayList<>();
        try {
            HttpResponseData resp = httpGet(url);
            Document doc = Jsoup.parse(resp.body, resp.finalUrl);
            doc.select("script, style, nav, header, footer, noscript").remove();

            Element article = doc.selectFirst("div[class~=content|article|detail|main|trs_editor|news]");
            if (article == null) article = doc.selectFirst("article");
            if (article == null) article = doc.body();

            if (article != null) {
                Set<String> uniqueLinks = new LinkedHashSet<>();
                for (Element a : article.select("a[href]")) {
                    String href = resolveUrl(resp.finalUrl, a.attr("href").trim());
                    if (href.startsWith("http")) {
                        uniqueLinks.add(href);
                        if (uniqueLinks.size() >= 5) break;
                    }
                }
                applyLinks.addAll(uniqueLinks);

                String rawHtmlText = Jsoup.parse(article.html().replaceAll("(?i)<(br|p|div|li|tr|h[1-6])[^>]*>", "\n")).text();
                // Fallback line split on preserved blocks
                Elements blocks = article.select("p, li, tr, h1, h2, h3, h4, div");
                List<String> lines = new ArrayList<>();
                if (!blocks.isEmpty()) {
                    for (Element b : blocks) {
                        if (b.children().size() > 3) continue;
                        String t = b.text().trim();
                        if (!t.isEmpty() && (lines.isEmpty() || !lines.get(lines.size() - 1).equals(t))) {
                            lines.add(t);
                            if (lines.size() >= 160) break;
                        }
                    }
                }
                if (lines.isEmpty() && !rawHtmlText.isEmpty()) {
                    lines.add(rawHtmlText);
                }
                if (!lines.isEmpty()) {
                    StringBuilder sb = new StringBuilder();
                    for (int i = 0; i < lines.size(); i++) {
                        if (i > 0) sb.append('\n');
                        sb.append(lines.get(i));
                    }
                    return new Models.DetailResult(sb.toString(), applyLinks);
                }
            }
        } catch (Exception exc) {
            return new Models.DetailResult(
                    "正文实时加载受限 (" + exc.getMessage() + ")，可点击下方按钮直接在手机浏览器打开企业官网查看。",
                    applyLinks
            );
        }
        return new Models.DetailResult(
                "该企业官网采用动态渲染页面，请直接点击下方【打开官网原网页投递】查看完整公告及投递简历。",
                applyLinks
        );
    }

    public String fetchLiveCompanyReviews(String companyName) {
        String cleanName = companyName == null ? "" : companyName.replaceAll("[（(].*?[)）]", "").trim();
        String[] queries = {
                cleanName + " 待遇 薪资 员工评价 口碑",
                cleanName + " 国资委 考核 营收 荣誉 报道"
        };
        List<String> snippets = new ArrayList<>();

        for (String q : queries) {
            try {
                String searchUrl = "https://cn.bing.com/search?q=" + URLEncoder.encode(q, "UTF-8");
                HttpResponseData resp = httpGet(searchUrl);
                Document doc = Jsoup.parse(resp.body, resp.finalUrl);
                Elements items = doc.select("li.b_algo");
                int count = 0;
                for (Element item : items) {
                    if (count >= 4) break;
                    Element h2 = item.selectFirst("h2");
                    Element caption = item.selectFirst("p");
                    if (caption == null) caption = item.selectFirst("div.b_caption");
                    if (h2 != null && caption != null) {
                        String titleTxt = h2.text().trim();
                        String descTxt = caption.text().trim();
                        String entry = "• 【" + titleTxt + "】\n  " + descTxt;
                        if (!snippets.contains(entry)) {
                            snippets.add(entry);
                            count++;
                        }
                    }
                }
            } catch (Exception ignored) {
            }
        }

        if (snippets.isEmpty()) {
            return "暂未从外部搜索页提取到新的增量网页摘要（可能受当前移动网络策略限制）。\n" +
                    "您可直接参考上方已内置的《" + cleanName + "》官媒评级、薪酬披露与员工口碑档案。";
        }
        StringBuilder sb = new StringBuilder();
        int limit = Math.min(snippets.size(), 6);
        for (int i = 0; i < limit; i++) {
            if (i > 0) sb.append("\n\n");
            sb.append(snippets.get(i));
        }
        return sb.toString();
    }

    public List<Models.JobAnnouncement> syncAllSources(
            List<Models.SiteInfo> officialSites, ProgressCallback progressCallback) {
        List<Models.JobAnnouncement> aggregated = Collections.synchronizedList(new ArrayList<>());
        ExecutorService executor = Executors.newFixedThreadPool(maxWorkers);
        CompletionService<TaskResult> cs = new ExecutorCompletionService<>(executor);

        int totalTasks = officialSites.size() + 4;
        for (Models.SiteInfo site : officialSites) {
            cs.submit(namedTask(site.company, () -> fetchSingleOfficialSite(site)));
        }
        cs.submit(namedTask("陕西全省央国企招聘汇总", this::fetchShaanxiSoeSpecialFeed));
        cs.submit(namedTask("国务院国资委", this::fetchSasacAnnouncements));
        cs.submit(namedTask("国聘网(陕西省市国企专区)", () -> fetchIguopinJobs("陕西", 1, 30)));
        cs.submit(namedTask("国聘网(全国央国企)", () -> fetchIguopinJobs("", 1, 30)));

        AtomicInteger completed = new AtomicInteger(0);
        for (int i = 0; i < totalTasks; i++) {
            try {
                Future<TaskResult> f = cs.take();
                TaskResult res = f.get();
                if (res.records != null) {
                    aggregated.addAll(res.records);
                }
                int done = completed.incrementAndGet();
                if (progressCallback != null) {
                    progressCallback.onProgress(done, totalTasks, res.sourceName, aggregated.size());
                }
            } catch (Exception ignored) {
                int done = completed.incrementAndGet();
                if (progressCallback != null) {
                    progressCallback.onProgress(done, totalTasks, "部分渠道", aggregated.size());
                }
            }
        }
        executor.shutdownNow();

        List<Models.JobAnnouncement> sorted = new ArrayList<>(aggregated);
        sorted.sort((a, b) -> {
            int dateCmp = b.publishDate.compareTo(a.publishDate);
            if (dateCmp != 0) return dateCmp;
            int aOfficial = "企业官网".equals(a.source) ? 1 : 0;
            int bOfficial = "企业官网".equals(b.source) ? 1 : 0;
            return Integer.compare(bOfficial, aOfficial);
        });
        return sorted;
    }

    private static class TaskResult {
        final String sourceName;
        final List<Models.JobAnnouncement> records;

        TaskResult(String sourceName, List<Models.JobAnnouncement> records) {
            this.sourceName = sourceName;
            this.records = records;
        }
    }

    private static Callable<TaskResult> namedTask(String name, Callable<List<Models.JobAnnouncement>> fn) {
        return () -> {
            try {
                return new TaskResult(name, fn.call());
            } catch (Exception e) {
                return new TaskResult(name, Collections.emptyList());
            }
        };
    }
}
