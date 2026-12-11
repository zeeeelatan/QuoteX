"""价格证据表、选项组字典与存储型号可选件表（D-069 第一步）。

- part_price_evidence：部件价格证据，存储 / 主机 / 网络三类通用（domain 区分）。
- storage_pricing_part 加 price_evidence_id / spare_evidence_id：新品价、备件价所用证据。
- device_option_group：选项组字典，按设备类型维护（单选 / 数量）。
- storage_device_option：型号配置器可选件，替代 storage_device_bom（旧表本步保留只读）。

Revision ID: 035
Revises: 034
Create Date: 2026-12-11
"""
import json

from alembic import op
import sqlalchemy as sa


revision = "035"
down_revision = "034"
branch_labels = None
depends_on = None


# (组名, 单选/数量, 默认归入的部件类别, 说明)；与 app/storage_pricing/options.py 的 STORAGE_OPTION_GROUPS 一致
STORAGE_GROUPS = [
    ("底座", "单选", ["控制框", "控制器底座", "引擎机框", "NAS机箱", "SAN交换机", "IB交换机", "集群交换",
                     "磁带库体", "备份底座", "分布式底座", "视频存储", "光盘存储", "存储网关"], "机框 / 机箱 / 整机底座"),
    ("控制器", "单选", ["控制器模块"], "控制器型号，数量为该型号控制器个数"),
    ("缓存", "数量", ["缓存"], None),
    ("硬盘", "数量", ["硬盘"], None),
    ("主机接口卡", "数量", ["主机接口卡"], None),
    ("光模块", "数量", ["光模块"], None),
    ("扩展柜", "数量", ["扩展柜底座"], None),
    ("磁带驱动", "数量", ["磁带驱动"], None),
    ("电源", "单选", [], None),
    ("导轨", "单选", [], None),
    ("软件许可", "数量", ["软件许可", "端口许可"], None),
    ("其他", "数量", ["备份组件"], "未归入其他组的部件"),
]


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS part_price_evidence (
            id SERIAL PRIMARY KEY,
            domain VARCHAR(16) NOT NULL,
            pn VARCHAR(128) NOT NULL,
            price_kind VARCHAR(16) NOT NULL,
            source_type VARCHAR(32) NOT NULL,
            site VARCHAR(32),
            order_code VARCHAR(128),
            url TEXT,
            title TEXT,
            raw_price DOUBLE PRECISION,
            currency VARCHAR(8),
            tax_included BOOLEAN,
            fx_rate DOUBLE PRECISION,
            price_cny_ex_tax DOUBLE PRECISION,
            derivation TEXT,
            collected_at DATE,
            confidence VARCHAR(16),
            note TEXT,
            created_at TIMESTAMP DEFAULT now(),
            updated_at TIMESTAMP DEFAULT now(),
            CONSTRAINT ck_part_price_evidence_domain CHECK (domain IN ('存储', '主机', '网络')),
            CONSTRAINT ck_part_price_evidence_kind CHECK (price_kind IN ('新品', '备件', '参考')),
            CONSTRAINT ck_part_price_evidence_source CHECK (
                source_type IN ('Dell官网', '渠道公开价', '海外翻新', '原厂目录价', '推算')
            )
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_part_price_evidence_domain_pn ON part_price_evidence (domain, pn)")

    for col in ("price_evidence_id", "spare_evidence_id"):
        op.execute(f"ALTER TABLE storage_pricing_part ADD COLUMN IF NOT EXISTS {col} INTEGER")
        op.execute(f"""
            DO $$ BEGIN
                ALTER TABLE storage_pricing_part ADD CONSTRAINT fk_storage_pricing_part_{col}
                    FOREIGN KEY ({col}) REFERENCES part_price_evidence (id) ON DELETE SET NULL;
            EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS device_option_group (
            id SERIAL PRIMARY KEY,
            domain VARCHAR(16) NOT NULL,
            name VARCHAR(32) NOT NULL,
            select_type VARCHAR(8) NOT NULL,
            part_classes JSONB NOT NULL DEFAULT '[]'::jsonb,
            sort_order INTEGER NOT NULL DEFAULT 0,
            note TEXT,
            updated_at TIMESTAMP DEFAULT now(),
            CONSTRAINT uq_device_option_group UNIQUE (domain, name),
            CONSTRAINT ck_device_option_group_domain CHECK (domain IN ('存储', '主机', '网络')),
            CONSTRAINT ck_device_option_group_type CHECK (select_type IN ('单选', '数量'))
        )
    """)
    conn = op.get_bind()
    for idx, (name, stype, classes, note) in enumerate(STORAGE_GROUPS, start=1):
        conn.execute(
            sa.text(
                "INSERT INTO device_option_group (domain, name, select_type, part_classes, sort_order, note) "
                "VALUES ('存储', :name, :stype, CAST(:classes AS jsonb), :sort, :note) "
                "ON CONFLICT (domain, name) DO NOTHING"
            ),
            {"name": name, "stype": stype, "classes": json.dumps(classes, ensure_ascii=False),
             "sort": idx * 10, "note": note},
        )

    op.execute("""
        CREATE TABLE IF NOT EXISTS storage_device_option (
            id SERIAL PRIMARY KEY,
            standard_id VARCHAR(64) NOT NULL,
            option_group VARCHAR(32) NOT NULL,
            select_type VARCHAR(8) NOT NULL,
            pn VARCHAR(128) NOT NULL,
            is_default BOOLEAN NOT NULL DEFAULT FALSE,
            default_qty DOUBLE PRECISION NOT NULL DEFAULT 0,
            max_qty DOUBLE PRECISION,
            sort_order INTEGER NOT NULL DEFAULT 0,
            note TEXT,
            created_at TIMESTAMP DEFAULT now(),
            updated_at TIMESTAMP DEFAULT now(),
            CONSTRAINT uq_storage_device_option UNIQUE (standard_id, option_group, pn),
            CONSTRAINT ck_storage_device_option_type CHECK (select_type IN ('单选', '数量')),
            CONSTRAINT ck_storage_device_option_qty CHECK (
                default_qty >= 0 AND (max_qty IS NULL OR max_qty >= default_qty)
            )
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_storage_device_option_standard_id ON storage_device_option (standard_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_storage_device_option_pn ON storage_device_option (pn)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS storage_device_option")
    op.execute("DROP TABLE IF EXISTS device_option_group")
    for col in ("spare_evidence_id", "price_evidence_id"):
        op.execute(f"ALTER TABLE storage_pricing_part DROP CONSTRAINT IF EXISTS fk_storage_pricing_part_{col}")
        op.execute(f"ALTER TABLE storage_pricing_part DROP COLUMN IF EXISTS {col}")
    op.execute("DROP TABLE IF EXISTS part_price_evidence")
