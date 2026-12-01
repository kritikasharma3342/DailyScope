
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from database.db import (
    add_tracked_brand,
    get_tracked_brands,
    delete_tracked_brand,
    save_brand_mention,
    get_brand_mentions,
    get_articles
)

from services.news.news_collector import collect_brand_news

from services.brandpulse.sentiment_service import (
    analyze_brand_mention
)


# ==========================================
# COMMON HELPERS
# ==========================================

def article_mentions_brand(article, brand_name):

    title = str(article.get("title") or "")
    description = str(article.get("description") or "")

    text = title + " " + description

    pattern = (
        r"(?<!\w)" +
        re.escape(brand_name.strip()) +
        r"(?!\w)"
    )

    return re.search(
        pattern,
        text,
        flags=re.IGNORECASE
    ) is not None


def get_brand_label(brand):

    if brand.get("brand_type") == "competitor":
        return f"{brand['brand_name']} (Competitor)"

    return brand["brand_name"]


def prepare_mentions_dataframe(mentions):

    if not mentions:
        return pd.DataFrame()

    df = pd.DataFrame(mentions)

    df["sentiment_score"] = pd.to_numeric(
        df["sentiment_score"],
        errors="coerce"
    )

    df["published_at"] = pd.to_datetime(
        df["published_at"],
        errors="coerce",
        utc=True
    )

    return df


def get_sentiment_metrics(df):

    if df.empty:

        return {
            "total": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "positive_pct": 0.0,
            "negative_pct": 0.0,
            "neutral_pct": 0.0,
            "average_score": 0.0
        }

    counts = df["sentiment"].value_counts()

    total = len(df)

    positive = int(counts.get("positive", 0))
    negative = int(counts.get("negative", 0))
    neutral = int(counts.get("neutral", 0))

    return {
        "total": total,
        "positive": positive,
        "negative": negative,
        "neutral": neutral,
        "positive_pct": positive / total * 100,
        "negative_pct": negative / total * 100,
        "neutral_pct": neutral / total * 100,
        "average_score": (
            float(df["sentiment_score"].mean())
            if df["sentiment_score"].notna().any()
            else 0.0
        )
    }


# ==========================================
# BRAND MANAGEMENT
# ==========================================

def render_brand_management(user_id):

    st.subheader("📌 Track Your Brands")

    with st.form("add_primary_brand_form"):

        brand_name = st.text_input(
            "Brand or Company Name",
            placeholder="Example: Samsung"
        )

        submitted = st.form_submit_button(
            "Add Brand"
        )

        if submitted:

            if not brand_name.strip():

                st.warning("Please enter a brand name.")

            else:

                success, result = add_tracked_brand(
                    user_id=user_id,
                    brand_name=brand_name.strip(),
                    brand_type="brand"
                )

                if success:

                    st.success("Brand added successfully.")
                    st.rerun()

                else:

                    st.error(str(result))

    brands = get_tracked_brands(user_id)

    primary_brands = [
        brand for brand in brands
        if brand["brand_type"] == "brand"
    ]

    if primary_brands:

        st.markdown("**Your Tracked Brands**")

        for brand in primary_brands:

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.write(
                        f"🏢 **{brand['brand_name']}**"
                    )

                    competitor_count = sum(
                        1 for item in brands
                        if item.get("parent_brand_id") == brand["id"]
                    )

                    st.caption(
                        f"{competitor_count} competitors tracked"
                    )

                with col2:

                    if st.button(
                        "Delete",
                        key=f"delete_brand_{brand['id']}"
                    ):

                        delete_tracked_brand(
                            user_id,
                            brand["id"]
                        )

                        st.rerun()

    else:

        st.info(
            "Add a primary brand to start monitoring."
        )

    return brands


# ==========================================
# COMPETITOR MANAGEMENT
# ==========================================

def render_competitor_management(user_id, brands):

    st.subheader("⚔️ Competitor Tracking")

    primary_brands = [
        brand for brand in brands
        if brand["brand_type"] == "brand"
    ]

    if not primary_brands:

        st.info(
            "Add a primary brand before adding competitors."
        )

        return

    brand_options = {
        brand["brand_name"]: brand["id"]
        for brand in primary_brands
    }

    with st.form("add_competitor_form"):

        selected_brand = st.selectbox(
            "Select primary brand",
            list(brand_options.keys())
        )

        competitor_name = st.text_input(
            "Competitor Name",
            placeholder="Example: Apple"
        )

        submitted = st.form_submit_button(
            "Add Competitor"
        )

        if submitted:

            if not competitor_name.strip():

                st.warning("Please enter a competitor name.")

            else:

                success, result = add_tracked_brand(
                    user_id=user_id,
                    brand_name=competitor_name.strip(),
                    brand_type="competitor",
                    parent_brand_id=brand_options[selected_brand]
                )

                if success:

                    st.success("Competitor added successfully.")
                    st.rerun()

                else:

                    st.error(str(result))

    competitors = [
        brand for brand in brands
        if brand["brand_type"] == "competitor"
    ]

    if competitors:

        st.markdown("**Tracked Competitors**")

        for competitor in competitors:

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.write(
                        f"**{competitor['brand_name']}**"
                    )

                    st.caption(
                        f"Competitor of: "
                        f"{competitor.get('parent_brand_name') or 'Unknown'}"
                    )

                with col2:

                    if st.button(
                        "Delete",
                        key=f"delete_competitor_{competitor['id']}"
                    ):

                        delete_tracked_brand(
                            user_id,
                            competitor["id"]
                        )

                        st.rerun()


# ==========================================
# BRAND NEWS SCANNING
# ==========================================

def scan_tracked_brands(brands):

    articles = get_articles(limit=10000)

    matched_count = 0
    saved_count = 0

    for brand in brands:

        for article in articles:

            if not article_mentions_brand(
                article,
                brand["brand_name"]
            ):
                continue

            matched_count += 1

            analysis = analyze_brand_mention(
                article.get("title", ""),
                article.get("description", "")
            )

            inserted = save_brand_mention(
                brand_id=brand["id"],
                article_id=article["id"],
                sentiment=analysis["sentiment"],
                sentiment_score=analysis["score"]
            )

            if inserted:
                saved_count += 1

    return {
        "scanned": len(articles),
        "matched": matched_count,
        "saved": saved_count
    }


def render_news_monitoring(brands):

    st.subheader("🔎 Brand News Monitoring")

    st.write(
        "Fetch company-specific news from Google News, "
        "then analyze the collected articles."
    )

    if not brands:

        st.info("Add a brand before collecting news.")

        return

    if st.button(
        "🌐 Fetch Brand News & Analyze",
        width="stretch"
    ):

        collection_results = []

        total_collected = 0
        total_duplicates = 0
        failed_brands = []

        with st.spinner(
            "Fetching targeted news for every tracked company..."
        ):

            for brand in brands:

                result = collect_brand_news(
                    brand["brand_name"]
                )

                collection_results.append(result)

                total_collected += result["collected"]
                total_duplicates += result["duplicates"]

                if result["error"]:

                    failed_brands.append(
                        f"{result['brand']}: {result['error']}"
                    )

        st.success(
            f"Targeted collection completed. "
            f"{total_collected} new articles added."
        )

        st.info(
            f"{total_duplicates} articles were already present."
        )

        for result in collection_results:

            with st.expander(
                f"Collection results: {result['brand']}"
            ):

                st.write(
                    f"New articles: {result['collected']}"
                )

                st.write(
                    f"Duplicates: {result['duplicates']}"
                )

                st.write(
                    f"Classification errors: "
                    f"{result['classification_errors']}"
                )

                if result["error"]:

                    st.error(result["error"])

        for error in failed_brands:
            st.warning(error)

        with st.spinner(
            "Matching articles and analyzing sentiment..."
        ):

            scan_result = scan_tracked_brands(brands)

        st.success(
            f"Scanned {scan_result['scanned']} articles."
        )

        st.info(
            f"Found {scan_result['matched']} brand/article matches. "
            f"Added {scan_result['saved']} new mentions."
        )

        if scan_result["matched"] == 0:

            st.warning(
                "No matching articles were found. "
                "Try checking the company name or fetching again later."
            )

    if st.button(
        "🔄 Scan Existing Articles",
        width="stretch"
    ):

        with st.spinner("Scanning existing articles..."):

            result = scan_tracked_brands(brands)

        st.success(
            f"Scanned {result['scanned']} articles."
        )

        st.info(
            f"Found {result['matched']} matches; "
            f"{result['saved']} were new."
        )


# ==========================================
# BRAND SENTIMENT ANALYTICS
# ==========================================

def render_brand_sentiment_analytics(brands):

    st.subheader("📊 Brand Sentiment Analytics")

    if not brands:

        st.info("No brands are being monitored.")

        return

    brand_options = {
        get_brand_label(brand): brand["id"]
        for brand in brands
    }

    selected_label = st.selectbox(
        "Select a company",
        list(brand_options.keys()),
        key="brandpulse_analytics_select"
    )

    brand_id = brand_options[selected_label]

    mentions = get_brand_mentions(
        brand_id,
        limit=5000
    )

    df = prepare_mentions_dataframe(mentions)

    if df.empty:

        st.info(
            "No mentions are available. Fetch targeted brand news first."
        )

        return

    metrics = get_sentiment_metrics(df)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "News Mentions",
        metrics["total"]
    )

    col2.metric(
        "Positive",
        f"{metrics['positive_pct']:.1f}%"
    )

    col3.metric(
        "Negative",
        f"{metrics['negative_pct']:.1f}%"
    )

    col4.metric(
        "Average Polarity",
        f"{metrics['average_score']:+.2f}"
    )

    sentiment_df = pd.DataFrame({
        "Sentiment": [
            "Positive",
            "Negative",
            "Neutral"
        ],
        "Percentage": [
            metrics["positive_pct"],
            metrics["negative_pct"],
            metrics["neutral_pct"]
        ]
    })

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:

        fig = px.pie(
            sentiment_df,
            names="Sentiment",
            values="Percentage",
            hole=0.48,
            title="Sentiment Share (%)"
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    with chart_col2:

        fig = px.bar(
            sentiment_df,
            x="Sentiment",
            y="Percentage",
            text="Percentage",
            title="Sentiment Distribution (%)"
        )

        fig.update_traces(
            texttemplate="%{text:.1f}%",
            textposition="outside"
        )

        fig.update_layout(
            yaxis_title="Percentage",
            yaxis_range=[0, 110]
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    # --------------------------------------
    # SOURCE DISTRIBUTION
    # --------------------------------------

    st.subheader("News Source Distribution")

    if "source" in df.columns:

        source_df = (
            df["source"]
            .fillna("Unknown")
            .replace("", "Unknown")
            .value_counts()
            .head(10)
            .reset_index()
        )

        source_df.columns = [
            "Source",
            "Articles"
        ]

        fig = px.bar(
            source_df,
            x="Articles",
            y="Source",
            orientation="h",
            title="Top News Sources"
        )

        fig.update_layout(
            yaxis={"categoryorder": "total ascending"}
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    # --------------------------------------
    # SENTIMENT TREND
    # --------------------------------------

    st.subheader("Sentiment Over Time")

    trend_df = df.dropna(
        subset=["published_at"]
    ).copy()

    if not trend_df.empty:

        trend_df["Date"] = (
            trend_df["published_at"].dt.date
        )

        daily = (
            trend_df.groupby(
                ["Date", "sentiment"]
            )
            .size()
            .reset_index(name="Articles")
        )

        fig = px.line(
            daily,
            x="Date",
            y="Articles",
            color="sentiment",
            markers=True,
            title="Daily News Sentiment"
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    else:

        st.info(
            "Published dates are not available for these articles."
        )

    # --------------------------------------
    # POTENTIAL COMPLAINT TOPICS
    # --------------------------------------

    st.subheader("🚨 Potential Negative News Topics")

    negative_df = df[
        df["sentiment"] == "negative"
    ]

    aspect_counts = {}

    for _, article in negative_df.iterrows():

        result = analyze_brand_mention(
            article.get("title", ""),
            article.get("description", "")
        )

        for aspect in result["complaint_aspects"]:

            aspect_counts[aspect] = (
                aspect_counts.get(aspect, 0) + 1
            )

    if aspect_counts:

        aspect_df = pd.DataFrame([
            {
                "Topic": topic,
                "Mentions": count
            }
            for topic, count in aspect_counts.items()
        ])

        aspect_df = aspect_df.sort_values(
            "Mentions",
            ascending=False
        )

        fig = px.bar(
            aspect_df,
            x="Topic",
            y="Mentions",
            title="Potential Negative News Topics"
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    elif negative_df.empty:

        st.info(
            "No negative news mentions were detected."
        )

    else:

        st.info(
            "Negative mentions exist, but no topic keywords matched."
        )

    # --------------------------------------
    # RECENT ARTICLES
    # --------------------------------------

    st.subheader("Recent Brand News")

    recent_df = df.sort_values(
        "published_at",
        ascending=False,
        na_position="last"
    ).head(15)

    for _, article in recent_df.iterrows():

        with st.container(border=True):

            st.markdown(
                f"**{article.get('title', 'Untitled')}**"
            )

            st.caption(
                f"{article.get('source', 'Unknown')} | "
                f"{article.get('sentiment', 'neutral').title()} | "
                f"Polarity: "
                f"{article.get('sentiment_score', 0):+.2f}"
            )

            description = article.get("description", "")

            if description:
                st.write(description)

            if article.get("url"):

                st.markdown(
                    f"[Read original article ↗]({article['url']})"
                )


# ==========================================
# BRAND COMPARISON
# ==========================================

def render_brand_comparison(brands):

    st.subheader("⚖️ Competitive Intelligence")

    primary_brands = [
        brand for brand in brands
        if brand["brand_type"] == "brand"
    ]

    if not primary_brands:

        st.info("Add a primary brand to compare companies.")

        return

    primary_options = {
        brand["brand_name"]: brand
        for brand in primary_brands
    }

    selected_name = st.selectbox(
        "Select the primary company",
        list(primary_options.keys()),
        key="brandpulse_compare_select"
    )

    selected_brand = primary_options[selected_name]

    competitors = [
        brand for brand in brands
        if (
            brand["brand_type"] == "competitor"
            and brand["parent_brand_id"] == selected_brand["id"]
        )
    ]

    comparison_brands = [
        selected_brand
    ] + competitors

    comparison_rows = []
    brand_data = {}

    for brand in comparison_brands:

        mentions = get_brand_mentions(
            brand["id"],
            limit=5000
        )

        df = prepare_mentions_dataframe(mentions)

        metrics = get_sentiment_metrics(df)

        brand_data[brand["brand_name"]] = df

        comparison_rows.append({
            "Company": brand["brand_name"],
            "News Mentions": metrics["total"],
            "Positive (%)": round(metrics["positive_pct"], 1),
            "Negative (%)": round(metrics["negative_pct"], 1),
            "Neutral (%)": round(metrics["neutral_pct"], 1),
            "Average Polarity": round(
                metrics["average_score"],
                3
            )
        })

    comparison_df = pd.DataFrame(
        comparison_rows
    )

    total_mentions = int(
        comparison_df["News Mentions"].sum()
    )

    st.markdown("### Company Overview")

    col1, col2 = st.columns(2)

    col1.metric(
        "Companies Compared",
        len(comparison_brands)
    )

    col2.metric(
        "Total Collected Mentions",
        total_mentions
    )

    st.dataframe(
        comparison_df,
        width="stretch",
        hide_index=True
    )

    if total_mentions == 0:

        st.warning(
            "No company-specific news has been collected yet. "
            "Use Fetch Brand News & Analyze above."
        )

        return

    if comparison_df["News Mentions"].min() < 5:

        st.warning(
            "At least one company has fewer than five mentions. "
            "Treat the comparison as preliminary until more articles "
            "have been collected."
        )

    # --------------------------------------
    # MENTION VOLUME
    # --------------------------------------

    st.markdown("### News Coverage Comparison")

    fig = px.bar(
        comparison_df,
        x="Company",
        y="News Mentions",
        text="News Mentions",
        title="Number of Collected News Articles"
    )

    fig.update_layout(
        yaxis_title="Article Mentions",
        xaxis_title="Company"
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    # --------------------------------------
    # SENTIMENT PERCENTAGES
    # --------------------------------------

    st.markdown("### Sentiment Share Comparison")

    sentiment_comparison = comparison_df.melt(
        id_vars=["Company"],
        value_vars=[
            "Positive (%)",
            "Negative (%)",
            "Neutral (%)"
        ],
        var_name="Sentiment",
        value_name="Percentage"
    )

    fig = px.bar(
        sentiment_comparison,
        x="Company",
        y="Percentage",
        color="Sentiment",
        barmode="group",
        text="Percentage",
        title="Positive, Negative and Neutral Coverage (%)"
    )

    fig.update_layout(
        yaxis_title="Percentage of Mentions",
        yaxis_range=[0, 110]
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    # --------------------------------------
    # AVERAGE POLARITY
    # --------------------------------------

    st.markdown("### Average Sentiment Comparison")

    fig = px.bar(
        comparison_df,
        x="Company",
        y="Average Polarity",
        color="Average Polarity",
        color_continuous_scale="RdYlGn",
        range_color=[-1, 1],
        title="Average Sentiment Polarity (-1 to +1)"
    )

    fig.update_layout(
        yaxis_title="Average Polarity",
        yaxis_range=[-1, 1]
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    # --------------------------------------
    # COVERAGE TREND
    # --------------------------------------

    st.markdown("### Competitive News Trend")

    trend_frames = []

    for company, df in brand_data.items():

        if df.empty:
            continue

        valid = df.dropna(
            subset=["published_at"]
        ).copy()

        if valid.empty:
            continue

        valid["Date"] = (
            valid["published_at"].dt.date
        )

        daily = (
            valid.groupby("Date")
            .size()
            .reset_index(name="Articles")
        )

        daily["Company"] = company

        trend_frames.append(daily)

    if trend_frames:

        combined_trend = pd.concat(
            trend_frames,
            ignore_index=True
        )

        fig = px.line(
            combined_trend,
            x="Date",
            y="Articles",
            color="Company",
            markers=True,
            title="Daily News Coverage by Company"
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    else:

        st.info(
            "Not enough published-date information for a coverage trend."
        )

    # --------------------------------------
    # RECENT COVERAGE SIDE BY SIDE
    # --------------------------------------

    st.markdown("### Recent Coverage by Company")

    columns = st.columns(
        len(comparison_brands)
    )

    for index, brand in enumerate(comparison_brands):

        df = brand_data[brand["brand_name"]]

        with columns[index]:

            st.markdown(
                f"**{brand['brand_name']}**"
            )

            if df.empty:

                st.caption("No articles collected.")

                continue

            recent = df.sort_values(
                "published_at",
                ascending=False,
                na_position="last"
            ).head(5)

            for _, article in recent.iterrows():

                with st.container(border=True):

                    st.caption(
                        article.get("source", "Unknown source")
                    )

                    st.write(
                        article.get("title", "Untitled article")
                    )

                    st.caption(
                        f"{str(article.get('sentiment', 'neutral')).title()} "
                        f"({article.get('sentiment_score', 0):+.2f})"
                    )

                    if article.get("url"):

                        st.markdown(
                            f"[Read article ↗]({article['url']})"
                        )


# ==========================================
# MAIN BRANDPULSE PAGE
# ==========================================

def render_brandpulse(user_id):

    st.subheader("🏢 BrandPulse")

    st.write(
        "Monitor company news, track competitors, "
        "analyze sentiment, and compare news coverage."
    )

    st.caption(
        "Sentiment is estimated using a local, rule-based "
        "keyword method. News sentiment is not a direct measure "
        "of customer satisfaction."
    )

    brands = render_brand_management(user_id)

    st.divider()

    render_competitor_management(
        user_id,
        brands
    )

    st.divider()

    render_news_monitoring(brands)

    st.divider()

    render_brand_sentiment_analytics(brands)

    st.divider()

    render_brand_comparison(brands)
