from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.sanitizer import count_words
from app.core.security import hash_password
from app.models import (
    Category,
    Chapter,
    ChapterContent,
    SiteSetting,
    Tag,
    User,
    Work,
    WorkContent,
    WorkTag,
)
from app.models.enums import CategoryScope, SerialStatus, UserRole, WorkStatus, WorkType
from app.services.anti_abuse import DEFAULT_SECURITY_CONFIG


async def seed_initial_data(db: AsyncSession) -> None:
    now = datetime.now(timezone.utc)

    # 1. Seed Super Admin if no users exist
    user_count = (await db.execute(select(func.count(User.id)))).scalar_one()
    admin_user: User | None = None
    if user_count == 0:
        admin_user = User(
            email=settings.DEFAULT_ADMIN_EMAIL.lower(),
            password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            nickname=settings.DEFAULT_ADMIN_NICKNAME,
            bio="纸短情长，慢读人间。",
            role=UserRole.SUPER_ADMIN.value,
            is_active=True,
            email_verified_at=now,
        )
        db.add(admin_user)
        await db.flush()
    else:
        admin_user = (
            await db.execute(select(User).where(User.role == UserRole.SUPER_ADMIN.value).limit(1))
        ).scalar_one_or_none()

    # 2. Seed Site Settings
    default_settings = {
        "site_info": {
            "site_name": settings.APP_NAME,
            "site_url": "",
            "seo_keywords": "现代文学,原创小说,短篇小说,连载小说,散文集,在线阅读",
            "hero_eyebrow": "MODERN LITERARY SPACE",
            "hero_title": "",
            "tagline": "安静阅读，自由写作",
            "description": "轻量、纯粹的现代小说与文学阅读空间，收录单篇与连载集。",
            "announcement": "",
            "footer_text": "素笺文学 · 安静阅读，自由写作",
            "icp_number": "",
            "public_security_number": "",
            "single_label": "单篇",
            "collection_label": "集",
            "single_description": "独立成篇的短篇小说、散文与随笔，片刻即可读完。",
            "collection_description": "长篇连载、散文集与系列故事合集，适合慢慢翻阅。",
            "launch_date": now.strftime("%Y-%m-%d"),
            "chronicle_quote": "",
            "enable_hitokoto": True,
            "quote_refresh_hours": 1,
            "chronicle_presets": [
                "今日无事，宜泡一盏清茶，读半卷闲书。",
                "凡是被认真记住的夜晚，都不会真正过去。",
                "好文字不必喧哗，只需留一盏不刺眼的灯。",
                "把未说完的故事，慢慢安放进纸页里。",
                "行至中途，不妨停下来读一段别人的风景。",
                "灯下读几页故事，把喧嚣留在门外。",
            ],
            "home_page_size": 10,
            "summary_max_length": 200,
            "logo_type": "text",
            "logo_text": "笺",
            "logo_image_url": "",
            "favicon_url": "",
        },
        "features": {
            "allow_registration": True,
            "allow_comments": True,
            "allow_custom_tags": True,
            "show_home_chronicle": True,
            "review_published_body_edit": True,
            "review_published_meta_edit": True,
        },
        "smtp": {
            "host": "",
            "port": 465,
            "use_tls": True,
            "user": "",
            "password": "",
            "from_email": "",
        },
        "review_notifications": {
            "enabled": False,
            "notify_super_admin": True,
            "super_admin_email": "",
            "notify_all_editors": False,
            "notify_selected_users": False,
            "selected_user_ids": [],
            "notify_author_on_approve": True,
            "notify_super_admin_on_featured_apply": True,
            "notify_applicant_on_featured_review": True,
        },
        "security": dict(DEFAULT_SECURITY_CONFIG),
    }
    for key, val in default_settings.items():
        exists = (await db.execute(select(SiteSetting).where(SiteSetting.key == key))).scalar_one_or_none()
        if not exists:
            db.add(SiteSetting(key=key, value=val, updated_by=admin_user.id if admin_user else None))

    # 3. Seed Categories (editable by super admin)
    cat_count = (await db.execute(select(func.count(Category.id)))).scalar_one()
    seeded_cats: dict[str, Category] = {}
    if cat_count == 0:
        initial_categories = [
            ("长篇连载", "long-serial", CategoryScope.COLLECTION.value, "章节体长篇小说连载", 1),
            ("散文集", "essay-collection", CategoryScope.COLLECTION.value, "主题散文与随笔合集", 2),
            ("短篇合集", "short-anthology", CategoryScope.COLLECTION.value, "系列中短篇小说集", 3),
            ("短篇小说", "short-fiction", CategoryScope.SINGLE.value, "独立完结的短篇故事", 4),
            ("随笔", "essay", CategoryScope.SINGLE.value, "生活观察与片刻记录", 5),
        ]
        for name, slug, scope, desc, order in initial_categories:
            cat = Category(name=name, slug=slug, scope=scope, description=desc, sort_order=order, is_active=True)
            db.add(cat)
            seeded_cats[slug] = cat
        await db.flush()

    # 4. Seed Tags
    tag_count = (await db.execute(select(func.count(Tag.id)))).scalar_one()
    seeded_tags: dict[str, Tag] = {}
    if tag_count == 0:
        initial_tags = [
            ("都市", "urban", True),
            ("悬疑", "mystery", True),
            ("治愈", "healing", True),
            ("日常", "slice-of-life", True),
            ("科幻", "sci-fi", True),
            ("现实", "realism", False),
        ]
        for name, slug, featured in initial_tags:
            t = Tag(
                name=name,
                slug=slug,
                is_featured=featured,
                created_by=admin_user.id if admin_user else None,
                usage_count=0,
            )
            db.add(t)
            seeded_tags[slug] = t
        await db.flush()

    # 5. Seed starter sample works (1 single + 1 collection with 2 chapters) ONCE on initial setup
    init_setting = (
        await db.execute(select(SiteSetting).where(SiteSetting.key == "system_init"))
    ).scalar_one_or_none()
    already_seeded_samples = bool(
        init_setting and isinstance(init_setting.value, dict) and init_setting.value.get("sample_works_seeded")
    )
    work_count = (await db.execute(select(func.count(Work.id)))).scalar_one()
    if work_count == 0 and admin_user and not already_seeded_samples:
        single_html = (
            "<p>冬末的雨总是下得极轻，像有人在窗纸外拿细毛笔一点一点描摹夜色。巷口那家只在九点以后亮灯的旧书铺，门楣上的木牌已经褪得发白，只剩半个「笺」字还勉强辨得出轮廓。</p>"
            "<p>我推门进去时，铜铃没有响——老板上周说它太吵，用一截棉线把铃舌系住了。屋里很暖，煤炉上坐着一把紫砂壶，水汽顺着书架爬上去，把上层那些平装旧书熏出淡淡的纸香。</p>"
            "<p>「今晚看点什么？」他头也不抬，手里正拿竹刀修补一册散了页的民国散文。</p>"
            "<p>「随便翻翻。」我在靠窗的小桌旁坐下，翻开手边一本没有封面的手抄本。扉页上只有一行蓝黑钢笔字：<em>凡是被认真记住的夜晚，都不会真正过去。</em></p>"
            "<p>窗外有晚归的电车叮当驶过，灯影在纸页上缓缓移动。那一刻我忽然觉得，所谓好故事，大抵就像这间无声的旧书铺——不必喧哗，只要留一盏不刺眼的灯，等愿意停下来的人自己推门进来。</p>"
        )
        single_work = Work(
            work_type=WorkType.SINGLE.value,
            author_id=admin_user.id,
            category_id=seeded_cats.get("short-fiction").id if seeded_cats.get("short-fiction") else None,
            title="雨夜旧书铺",
            summary="巷口只在九点以后亮灯的旧书铺，和一册没有封面的手抄本。",
            status=WorkStatus.PUBLISHED.value,
            word_count=count_words(single_html),
            is_featured=True,
            featured_order=1,
            published_at=now,
        )
        db.add(single_work)
        await db.flush()
        db.add(
            WorkContent(
                work_id=single_work.id,
                content_html=single_html,
                draft_title=single_work.title,
                draft_summary=single_work.summary,
                draft_content_html=single_html,
                has_pending_revision=False,
            )
        )
        for slug in ("healing", "daily", "slice-of-life"):
            t = seeded_tags.get(slug)
            if t:
                db.add(WorkTag(work_id=single_work.id, tag_id=t.id))
                t.usage_count += 1

        ch1_html = (
            "<p>海雾是在黎明前四十分钟漫过防波堤的。林川把最后一枚黄铜气压计擦净，挂回灯塔值班室的松木墙上，指针微微向左偏了两格——这是南风转潮的信号。</p>"
            "<p>这座建于七十年前的白色灯塔早已改由自动控制系统值守，只留一名巡检员每半月来校准一次光学透镜。可林川还是习惯每天天亮前把旋梯扫一遍，仿佛那盏旋转了一整个世纪的菲涅耳透镜依然需要人的体温去照看。</p>"
            "<p>七点零五分，码头的交通艇发来短讯：有一箱寄往「北礁灯塔」的匿名包裹，没有任何寄件人地址，只在牛皮纸角上画着一只缺了一角的罗盘。</p>"
        )
        ch2_html = (
            "<p>包裹比想象中轻得多。剪开麻绳后，里面并不是什么精密仪器，而是一只磨得发亮的铁皮饼干盒。</p>"
            "<p>盒盖内侧贴着一张发黄的航道图，几处礁石旁边用红铅笔标着日期，最早的一行写于一九八三年秋。而在航道图下方，静静躺着三封尚未拆封的信，信封上的收件人名字，竟然与林川外祖父的旧航海日志完全一致。</p>"
            "<p>海风忽然撞响了铁窗。林川望向雾气渐散的海面，远处的航标灯一明一灭，像一段被遗忘多年的摩斯电码，正等待有人重新译出开头。</p>"
        )
        col_work = Work(
            work_type=WorkType.COLLECTION.value,
            author_id=admin_user.id,
            category_id=seeded_cats.get("long-serial").id if seeded_cats.get("long-serial") else None,
            title="北礁灯塔来信",
            summary="一座半自动化的海岛老灯塔，一个画着缺角罗盘的匿名包裹，牵出跨越四十年的航海往事。",
            status=WorkStatus.PUBLISHED.value,
            serial_status=SerialStatus.ONGOING.value,
            word_count=count_words(ch1_html) + count_words(ch2_html),
            is_featured=True,
            featured_order=2,
            published_at=now,
            last_chapter_at=now,
        )
        db.add(col_work)
        await db.flush()

        ch1 = Chapter(
            work_id=col_work.id,
            title="第一章 漫过防波堤的海雾",
            sort_order=1,
            word_count=count_words(ch1_html),
            status=WorkStatus.PUBLISHED.value,
            published_at=now,
        )
        ch2 = Chapter(
            work_id=col_work.id,
            title="第二章 缺角的罗盘",
            sort_order=2,
            word_count=count_words(ch2_html),
            status=WorkStatus.PUBLISHED.value,
            published_at=now,
        )
        db.add_all([ch1, ch2])
        await db.flush()
        db.add_all(
            [
                ChapterContent(
                    chapter_id=ch1.id,
                    content_html=ch1_html,
                    draft_title=ch1.title,
                    draft_content_html=ch1_html,
                    has_pending_revision=False,
                ),
                ChapterContent(
                    chapter_id=ch2.id,
                    content_html=ch2_html,
                    draft_title=ch2.title,
                    draft_content_html=ch2_html,
                    has_pending_revision=False,
                ),
            ]
        )
        for slug in ("mystery", "urban"):
            t = seeded_tags.get(slug)
            if t:
                db.add(WorkTag(work_id=col_work.id, tag_id=t.id))
                t.usage_count += 1

    if not already_seeded_samples:
        if init_setting:
            init_setting.value = {**(init_setting.value or {}), "sample_works_seeded": True}
        else:
            db.add(
                SiteSetting(
                    key="system_init",
                    value={"sample_works_seeded": True},
                    updated_by=admin_user.id if admin_user else None,
                )
            )

    # 6. Reconcile chapter & collection word counts and latest chapter timestamps on startup
    ch_rows = (
        await db.execute(select(Chapter, ChapterContent).join(ChapterContent, ChapterContent.chapter_id == Chapter.id))
    ).all()
    for ch, cc in ch_rows:
        source_html = cc.content_html if ch.status == WorkStatus.PUBLISHED.value else (cc.draft_content_html or cc.content_html)
        ch.word_count = count_words(source_html)
    await db.flush()

    collections = (
        await db.execute(select(Work).where(Work.work_type == WorkType.COLLECTION.value))
    ).scalars().all()
    for col in collections:
        total_words, latest_pub = (
            await db.execute(
                select(
                    func.coalesce(func.sum(Chapter.word_count), 0),
                    func.max(Chapter.published_at),
                ).where(
                    Chapter.work_id == col.id,
                    Chapter.status == WorkStatus.PUBLISHED.value,
                )
            )
        ).one()
        col.word_count = int(total_words or 0)
        if latest_pub:
            col.last_chapter_at = latest_pub

    await db.commit()
