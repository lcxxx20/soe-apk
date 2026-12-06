package org.china.soe.soerecruit;

import java.util.List;

public final class Models {

    private Models() {
    }

    public static class SiteInfo {
        public final String company;
        public final String region;
        public final String url;

        public SiteInfo(String company, String region, String url) {
            this.company = company;
            this.region = region;
            this.url = url;
        }
    }

    public static class JobAnnouncement {
        public final String source;
        public final String company;
        public final String title;
        public final String publishDate;
        public final String region;
        public final String detailUrl;
        public final String summary;
        public final String fetchedAt;

        public JobAnnouncement(
                String source,
                String company,
                String title,
                String publishDate,
                String region,
                String detailUrl,
                String summary,
                String fetchedAt
        ) {
            this.source = source;
            this.company = company;
            this.title = title;
            this.publishDate = publishDate;
            this.region = region;
            this.detailUrl = detailUrl;
            this.summary = summary;
            this.fetchedAt = fetchedAt;
        }
    }

    public static class EnterpriseReview {
        public final String companyKey;
        public final String companyName;
        public final String region;
        public final String tags;
        public final String officialMediaReview;
        public final String salaryAndBenefits;
        public final String folkAndEmployeeReview;
        public final String liveWebSnippets;
        public final String updatedAt;

        public EnterpriseReview(
                String companyKey,
                String companyName,
                String region,
                String tags,
                String officialMediaReview,
                String salaryAndBenefits,
                String folkAndEmployeeReview,
                String liveWebSnippets,
                String updatedAt
        ) {
            this.companyKey = companyKey;
            this.companyName = companyName;
            this.region = region;
            this.tags = tags;
            this.officialMediaReview = officialMediaReview;
            this.salaryAndBenefits = salaryAndBenefits;
            this.folkAndEmployeeReview = folkAndEmployeeReview;
            this.liveWebSnippets = liveWebSnippets;
            this.updatedAt = updatedAt;
        }
    }

    public static class DetailResult {
        public final String bodyText;
        public final List<String> applyLinks;

        public DetailResult(String bodyText, List<String> applyLinks) {
            this.bodyText = bodyText;
            this.applyLinks = applyLinks;
        }
    }

    public static String formatReviewBlock(EnterpriseReview rev) {
        if (rev == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        sb.append("★ 【企业口碑档案】").append(rev.companyName).append(" (").append(rev.region).append(")\n\n");
        sb.append("【核心标签】").append(rev.tags).append("\n\n");
        sb.append("【官媒与国资评价】").append(rev.officialMediaReview).append("\n\n");
        sb.append("【薪酬与福利披露】").append(rev.salaryAndBenefits).append("\n\n");
        sb.append("【民间与员工评论】").append(rev.folkAndEmployeeReview);
        if (rev.liveWebSnippets != null && !rev.liveWebSnippets.trim().isEmpty()) {
            sb.append("\n\n【全网实时深搜动态 (").append(rev.updatedAt).append(")】\n")
              .append(rev.liveWebSnippets);
        }
        return sb.toString();
    }
}
