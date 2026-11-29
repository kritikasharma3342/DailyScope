
import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import datetime, time

from database.db import (
    initialize_database,
    create_user,
    authenticate_user,
    get_user_preferences,
    save_user_preferences,
    get_saved_articles,
    delete_saved_article,
    save_article,
    get_articles,
    get_article_count
)

from services.news.news_collector import (
    collect_all_news,
    NEWS_CATEGORIES
)

from services.recommendations.recommendation_service import (
    recommend_articles
)


# ==========================================
# DATABASE
# ==========================================

initialize_database()


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="DailyScope | Intelligence Hub",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# SESSION STATE
# ==========================================

if "user" not in st.session_state:
    st.session_state.user = None

if "news_fetch_results" not in st.session_state:
    st.session_state.news_fetch_results = None


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def get_confidence(article):

    value = article.get("prediction_confidence")

    if value is None:
        return None

    try:
        return max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return None


def get_confidence_statistics(articles):

    scores = [
        get_confidence(article)
        for article in articles
    ]

    scores = [
        score for score in scores
        if score is not None
    ]

    if not scores:
        return {
            "average": None,
            "high_confidence": 0,
            "available": 0
        }

    return {
        "average": sum(scores) / len(scores),
        "high_confidence": sum(
            score >= 80 for score in scores
        ),
        "available": len(scores)
    }


# ==========================================
# CUSTOM CSS
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #0b1120;
    color: #e5e7eb;
}

[data-testid="stSidebar"] {
    background-color: #111827;
    border-right: 1px solid #263244;
}

[data-testid="stSidebar"] h1 {
    color: #60a5fa;
}

.main-title {
    font-size: 36px;
    font-weight: 800;
    color: #f8fafc;
}

.subtitle {
    color: #94a3b8;
    font-size: 15px;
}

.metric-card {
    background-color: #151f32;
    border: 1px solid #26364d;
    padding: 22px;
    border-radius: 12px;
}

.metric-label {
    color: #94a3b8;
    font-size: 14px;
}

.metric-value {
    color: #f8fafc;
    font-size: 30px;
    font-weight: bold;
    margin-top: 8px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# AUTHENTICATION
# ==========================================

def authentication_screen():

    st.markdown(
        '<div class="main-title" style="text-align:center;">'
        '🌐 DailyScope</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p style="text-align:center;color:#94a3b8;">'
        'Your Personalized News & Business Intelligence Platform'
        '</p>',
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 2, 1])

    with center:

        auth_option = st.radio(
            "Account",
            ["Login", "Register"],
            horizontal=True
        )

        if auth_option == "Login":

            st.subheader("Welcome Back 👋")

            with st.form("login_form"):

                email = st.text_input("Email Address")

                password = st.text_input(
                    "Password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "Login",
                    width="stretch"
                )

                if submitted:

                    user = authenticate_user(email, password)

                    if user:
                        st.session_state.user = user
                        st.rerun()

                    else:
                        st.error("Invalid email or password.")

        else:

            st.subheader("Create Your Account ✨")

            with st.form("register_form"):

                username = st.text_input("Username")
                email = st.text_input("Email Address")

                password = st.text_input(
                    "Password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "Create Account",
                    width="stretch"
                )

                if submitted:

                    if password != confirm_password:
                        st.error("Passwords do not match.")

                    else:

                        success, message = create_user(
                            username,
                            email,
                            password
                        )

                        if success:
                            st.success(message)
                            st.info("You can now log in.")

                        else:
                            st.error(message)


# ==========================================
# NEWS ARTICLE DISPLAY
# ==========================================

def display_news_article(article, user_id):

    with st.container(border=True):

        st.caption(
            f"{article['category']} • {article['source']}"
        )

        st.markdown(f"### {article['title']}")

        confidence = get_confidence(article)

        if confidence is not None:

            confidence_col, label_col = st.columns([4, 1])

            with confidence_col:
                st.caption("ML Classification Confidence")
                st.progress(confidence / 100)

            with label_col:
                st.caption("Confidence")
                st.markdown(f"**{confidence:.2f}%**")

        description = article.get("description", "")

        if description:
            st.write(description)

        published = article.get("published_at", "")

        if published:
            st.caption(f"Published: {published}")

        col1, col2 = st.columns([1, 4])

        with col1:

            if st.button(
                "🔖 Save",
                key=f"save_{article['id']}"
            ):

                success = save_article(
                    user_id,
                    article["title"],
                    article["url"],
                    article["category"]
                )

                if success:
                    st.success("Article saved!")
                else:
                    st.info("Already in your reading list.")

        with col2:

            st.link_button(
                "Read Original Article ↗",
                article["url"]
            )


# ==========================================
# RECOMMENDATION DISPLAY
# ==========================================

def display_recommendation(article, user_id):

    with st.container(border=True):

        st.caption(
            f"{article['category']} • {article['source']}"
        )

        st.markdown(f"### {article['title']}")

        score = article["recommendation_score"]

        st.caption("Personalization Match")

        score_col, reason_col = st.columns([1, 2])

        with score_col:
            st.metric("Content Match", f"{score:.2f}%")

        with reason_col:
            st.write("**Why recommended**")
            st.write(article["recommendation_reason"])

        confidence = get_confidence(article)

        if confidence is not None:
            st.caption(
                f"ML Classification Confidence: {confidence:.2f}%"
            )

        description = article.get("description", "")

        if description:
            st.write(description)

        col1, col2 = st.columns([1, 4])

        with col1:

            if st.button(
                "🔖 Save",
                key=f"recommend_save_{article['id']}"
            ):

                success = save_article(
                    user_id,
                    article["title"],
                    article["url"],
                    article["category"]
                )

                if success:
                    st.success("Article saved!")
                else:
                    st.info("Already saved.")

        with col2:

            st.link_button(
                "Read Original Article ↗",
                article["url"]
            )


# ==========================================
# MAIN APPLICATION
# ==========================================

if st.session_state.user is None:

    authentication_screen()

else:

    current_user = st.session_state.user
    user_id = current_user["id"]

    preferences = get_user_preferences(user_id)

    # ======================================
    # SIDEBAR
    # ======================================

    with st.sidebar:

        st.markdown("# 🌐 DailyScope")

        st.caption("PERSONALIZED INTELLIGENCE PLATFORM")

        st.divider()

        st.markdown(
            f"### 👋 Hello, {current_user['username']}"
        )

        st.caption(current_user["email"])

        page = st.radio(
            "NAVIGATION",
            [
                "Dashboard",
                "News Intelligence",
                "For You",
                "Saved Articles",
                "BrandPulse",
                "AI Assistant",
                "Daily Digest",
                "Settings"
            ]
        )

        st.divider()

        if st.button("Logout", width="stretch"):

            st.session_state.user = None
            st.rerun()

        st.caption("DailyScope v1.0.0")

    # ======================================
    # HEADER
    # ======================================

    st.markdown(
        '<div class="main-title">DailyScope</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">'
        'Your personalized news and business intelligence hub.'
        '</div>',
        unsafe_allow_html=True
    )

    st.write("")

    # ======================================
    # DASHBOARD
    # ======================================

    if page == "Dashboard":

        st.markdown(
            f"### Welcome back, {current_user['username']} 👋"
        )

        st.caption(
            datetime.now().strftime("%A, %d %B %Y")
        )

        all_articles = get_articles(limit=10000)

        article_count = get_article_count()

        saved_count = len(get_saved_articles(user_id))

        confidence_stats = get_confidence_statistics(
            all_articles
        )

        average_confidence = confidence_stats["average"]

        average_display = (
            f"{average_confidence:.1f}%"
            if average_confidence is not None
            else "N/A"
        )

        col1, col2, col3, col4 = st.columns(4)

        metrics = [
            ("📰", "Articles Collected", article_count),
            ("🔖", "Saved Articles", saved_count),
            ("🎯", "Average ML Confidence", average_display),
            ("⭐", "High Confidence Articles",
             confidence_stats["high_confidence"])
        ]

        for col, metric in zip(
            [col1, col2, col3, col4],
            metrics
        ):

            with col:

                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">
                        {metric[0]} {metric[1]}
                    </div>
                    <div class="metric-value">
                        {metric[2]}
                    </div>
                </div>
                """, unsafe_allow_html=True)

        st.write("")

        if all_articles:

            st.subheader("News Classification Analytics")

            category_counts = pd.DataFrame(all_articles)

            category_counts = (
                category_counts["category"]
                .value_counts()
                .reset_index()
            )

            category_counts.columns = [
                "Category", "Articles"
            ]

            chart_col1, chart_col2 = st.columns(2)

            with chart_col1:

                fig = px.pie(
                    category_counts,
                    names="Category",
                    values="Articles",
                    title="Article Distribution by Category",
                    hole=0.5
                )

                fig.update_layout(
                    paper_bgcolor="#151f32",
                    plot_bgcolor="#151f32",
                    font_color="#e5e7eb"
                )

                st.plotly_chart(fig, width="stretch")

            with chart_col2:

                fig2 = px.bar(
                    category_counts,
                    x="Category",
                    y="Articles",
                    title="Articles per Category",
                    text="Articles"
                )

                fig2.update_layout(
                    paper_bgcolor="#151f32",
                    plot_bgcolor="#151f32",
                    font_color="#e5e7eb"
                )

                st.plotly_chart(fig2, width="stretch")

            st.subheader("ML Model Confidence Overview")

            confidence_values = [
                get_confidence(article)
                for article in all_articles
            ]

            confidence_values = [
                value for value in confidence_values
                if value is not None
            ]

            if confidence_values:

                confidence_df = pd.DataFrame({
                    "Confidence": confidence_values
                })

                fig3 = px.histogram(
                    confidence_df,
                    x="Confidence",
                    nbins=10,
                    title="Distribution of Prediction Confidence"
                )

                fig3.update_layout(
                    paper_bgcolor="#151f32",
                    plot_bgcolor="#151f32",
                    font_color="#e5e7eb"
                )

                st.plotly_chart(fig3, width="stretch")

            st.subheader("Latest Collected News")

            for article in all_articles[:5]:

                st.markdown(f"**{article['title']}**")

                st.caption(
                    f"{article['category']} • {article['source']}"
                )

        else:

            st.info("No news collected yet.")

    # ======================================
    # NEWS INTELLIGENCE
    # ======================================

    elif page == "News Intelligence":

        st.subheader("📰 News Intelligence")

        st.write(
            "Discover current news from multiple categories."
        )

        col1, col2 = st.columns([3, 1])

        with col1:

            search = st.text_input(
                "Search News",
                placeholder="Search AI, technology, business..."
            )

        with col2:

            st.write("")

            fetch_clicked = st.button(
                "🔄 Fetch Latest News",
                width="stretch"
            )

        if fetch_clicked:

            with st.spinner("Collecting latest news..."):

                result = collect_all_news()

                st.session_state.news_fetch_results = result

            st.success(
                f"Collection finished! "
                f"{result['total_collected']} new articles added."
            )

            if result["total_duplicates"]:
                st.info(
                    f"{result['total_duplicates']} duplicate articles skipped."
                )

            for feed_result in result["results"]:

                if feed_result["error"]:
                    st.warning(
                        f"{feed_result['category']}: "
                        f"{feed_result['error']}"
                    )

        selected_category = st.selectbox(
            "Choose a category",
            ["All"] + NEWS_CATEGORIES
        )

        personalized = st.checkbox(
            "Show only my preferred interests",
            value=False
        )

        selected_interests = preferences["interests"]

        if personalized and not selected_interests:
            st.warning(
                "Choose interests in Settings to personalize your feed."
            )

        articles = get_articles(
            category=selected_category,
            search=search if search else None,
            limit=200
        )

        if personalized and selected_interests:

            articles = [
                article for article in articles
                if article["category"] in selected_interests
            ]

        confidence_stats = get_confidence_statistics(articles)

        metric1, metric2, metric3 = st.columns(3)

        metric1.metric("Articles Found", len(articles))

        average = confidence_stats["average"]

        metric2.metric(
            "Average ML Confidence",
            f"{average:.1f}%" if average is not None else "N/A"
        )

        metric3.metric(
            "High Confidence (80%+)",
            confidence_stats["high_confidence"]
        )

        st.divider()

        if articles:

            for article in articles:
                display_news_article(article, user_id)

        else:
            st.info("No articles found.")

    # ======================================
    # FOR YOU - PERSONALIZED RECOMMENDATIONS
    # ======================================

    elif page == "For You":

        st.subheader("✨ Recommended For You")

        st.write(
            "News selected using your interests and saved reading history."
        )

        all_articles = get_articles(limit=10000)

        saved_articles = get_saved_articles(user_id)

        interests = preferences["interests"]

        if interests:

            st.caption(
                "Your interests: " + ", ".join(interests)
            )

        else:

            st.info(
                "You haven't selected any interests yet. "
                "Your saved articles can still help personalize "
                "recommendations. Select interests in Settings "
                "for better results."
            )

        st.caption(
            f"Using {len(saved_articles)} saved articles "
            f"and {len(all_articles)} collected articles."
        )

        if not all_articles:

            st.warning(
                "Collect news first to generate recommendations."
            )

        else:

            with st.spinner(
                "Finding articles relevant to you..."
            ):

                recommendations = recommend_articles(
                    articles=all_articles,
                    saved_articles=saved_articles,
                    interests=interests,
                    limit=20
                )

            if recommendations:

                st.success(
                    f"{len(recommendations)} personalized "
                    "recommendations generated."
                )

                for article in recommendations:

                    display_recommendation(
                        article,
                        user_id
                    )

            else:

                st.info(
                    "No recommendations are available right now."
                )

    # ======================================
    # SAVED ARTICLES
    # ======================================

    elif page == "Saved Articles":

        st.subheader("🔖 Your Saved Articles")

        saved_articles = get_saved_articles(user_id)

        if not saved_articles:

            st.info("You haven't saved any articles yet.")

        else:

            for article in saved_articles:

                with st.container(border=True):

                    st.markdown(
                        f"### {article['article_title']}"
                    )

                    st.caption(
                        article["article_category"]
                    )

                    st.link_button(
                        "Read Article ↗",
                        article["article_url"]
                    )

                    if st.button(
                        "Remove",
                        key=f"delete_{article['id']}"
                    ):

                        delete_saved_article(
                            user_id,
                            article["id"]
                        )

                        st.rerun()

    # ======================================
    # BRANDPULSE
    # ======================================

    elif page == "BrandPulse":

        st.subheader("🏢 BrandPulse")

        st.write(
            "Business reputation and customer intelligence."
        )

        brand = st.text_input(
            "Enter a brand or company name",
            placeholder="Example: Samsung"
        )

        if st.button("Analyze Brand"):

            if brand.strip():

                st.session_state.selected_brand = brand.strip()

                st.success(
                    f"{brand.strip()} selected for analysis."
                )

            else:

                st.warning("Please enter a brand name.")

        st.info(
            "Sentiment analysis, competitor monitoring, complaint "
            "classification and NVIDIA Kumo predictions will be "
            "implemented in the BrandPulse phase."
        )

    # ======================================
    # AI ASSISTANT
    # ======================================

    elif page == "AI Assistant":

        st.subheader("🤖 DailyScope AI Assistant")

        st.write(
            "Ask questions about collected news and business information."
        )

        question = st.chat_input(
            "Ask DailyScope something..."
        )

        if question:

            st.chat_message("user").write(question)

            st.chat_message("assistant").write(
                "The RAG retrieval pipeline and language model "
                "will be connected in the upcoming phase."
            )

    # ======================================
    # DAILY DIGEST
    # ======================================

    elif page == "Daily Digest":

        st.subheader("📨 Personalized Daily Digest")

        with st.form("digest_preferences_form"):

            email = st.text_input(
                "Email Address",
                value=preferences["digest_email"]
            )

            try:

                default_time = datetime.strptime(
                    preferences["digest_time"],
                    "%H:%M"
                ).time()

            except (ValueError, TypeError):

                default_time = time(9, 0)

            delivery_time = st.time_input(
                "Preferred delivery time",
                value=default_time
            )

            submitted = st.form_submit_button(
                "Save Digest Preferences"
            )

            if submitted:

                save_user_preferences(
                    user_id,
                    preferences["interests"],
                    email,
                    delivery_time.strftime("%H:%M")
                )

                st.success(
                    "Digest preferences saved successfully!"
                )

    # ======================================
    # SETTINGS
    # ======================================

    elif page == "Settings":

        st.subheader("⚙️ Account Settings")

        st.write("**Username:**", current_user["username"])

        st.write("**Email:**", current_user["email"])

        st.divider()

        st.subheader("Personal News Interests")

        selected_interests = st.multiselect(
            "Choose your preferred news categories",
            NEWS_CATEGORIES,
            default=[
                item for item in preferences["interests"]
                if item in NEWS_CATEGORIES
            ]
        )

        if st.button("Save Interests"):

            save_user_preferences(
                user_id,
                selected_interests,
                preferences["digest_email"],
                preferences["digest_time"]
            )

            st.success("Your interests have been saved!")

            st.rerun()

        st.divider()

        st.subheader("About DailyScope")

        st.write(
            "DailyScope is a personalized news and business "
            "intelligence platform combining machine learning, "
            "recommendation systems, sentiment analysis and RAG."
        )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "DailyScope | Personalized News & Business Intelligence"
)
