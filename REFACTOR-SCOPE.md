# REFACTOR-SCOPE

## 1. 基本信息

| 项目 | 内容 |
| --- | --- |
| 团队 | ＿＿＿＿＿＿（3–4 人） |
| 仓库 | `BIRU-Scop/tenzu-back`，基线 `5d545f9`（2026-12-09 克隆） |
| 靶点 | T4：测试覆盖薄弱的高风险模块 |
| 重构类型 | 为用户/认证序列化层补充契约测试与结构化契约制品 |
| 预计周期 | 第 1 周定范围，第 2 周建基线，第 3 周提交 MR |

## 2. 选定区域与证据

### 2.1 区域

- `src/users/serializers/`：`UserAvatarBaseSerializer`、`UserNestedSerializer`、`UserSerializer`；
- `src/auth/serializers.py`：`SocialProvider`、`AuthConfigSerializer`；
- `src/tests/users/test_serializers.py`：现有测试仅 2 条，均只覆盖头像 URL。

### 2.2 证据

| 证据 | 位置 | 观察 |
| --- | --- | --- |
| E1 | `src/tests/users/test_serializers.py` | 只有 `test_user_avatar_mixin_serializer_with_avatar` 和 `..._without_avatar` 两条测试 |
| E2 | `src/users/serializers/nested.py` | `UserNestedSerializer` 暴露 `id`、`username`、`full_name`、`color`、`email`、`avatar` |
| E3 | `src/users/serializers/__init__.py` | `UserSerializer` 在嵌套字段上增加 `lang`、`auto_save_message_is_read` |
| E4 | `src/users/serializers/mixins.py` | 头像 URL 由 `resolve_avatar` 生成，输入可以是 BaseSchema、dict 或模型 |
| E5 | `src/auth/serializers.py` | `AuthConfigSerializer` 嵌套 `SocialProvider`，`client_id` 可选 |

### 2.3 为什么这是高风险

`email` 属于 PII；`UserNestedSerializer` 被项目/工作区成员接口复用。如果后续重构把 `password`、`is_superuser`、`is_staff` 或内部字段带进序列化输出，现有测试不会失败。当前缺少三类保护：

1. 字段白名单：允许哪些字段、禁止哪些字段；
2. 别名契约：`BaseSchema` 使用 `to_camel`，前端依赖 `fullName` 等别名；
3. 空值/非法值行为：`avatar=None`、非法 `email` 的行为没有被固定。

## 3. 范围

### 3.1 改什么

- 新增 `src/tests/users/test_user_serialization_contracts.py`，覆盖：
  - `UserNestedSerializer` 的精确字段集合与敏感字段排除；
  - `UserSerializer` 的扩展字段与 camelCase 别名；
  - 头像 URL 的绝对地址契约与 `None` 契约；
  - 非法 email 的 `ValidationError`；
  - `AuthConfigSerializer` / `SocialProvider` 的结构契约。
- 新增 `docs/agent/api/repo/contracts.yaml` 等结构化制品，把上述契约写成可审查的 YAML；
- 新增 `scripts/serialization_snapshot.py`，输出固定样例的 JSON 快照，用于重构前后逐字段 diff；
- 不修改生产代码的序列化字段与 API 行为。

### 3.2 不改什么

- 不改 `users`/`auth` 的模型、迁移、API 路由与业务逻辑；
- 不重构 `resolve_avatar` 的实现（本次只固定其外部契约）；
- 不处理认证流程、OIDC、社交登录回调；
- 不引入新的测试框架或数据库；
- 不修改与序列化无关的模块（避免 MR 出现“顺手改动”）。

## 4. 风险与假设

| 编号 | 风险/假设 | 应对 |
| --- | --- | --- |
| R1 | 现有测试依赖 Docker 开发环境，本机未跑通 | 第 2 周先在 `buildrun/docker/docker-compose/dev-env` 跑通 `task test -- tests/users/test_serializers.py` |
| R2 | `UserSerializer` 的 `lang` 来自模型字段，构造方式可能因版本不同而变化 | 测试用 `UserNestedSerializer` 的 dump 构造 `UserSerializer`，不直接依赖未保存模型 |
| R3 | 头像 URL 依赖 `BACKEND_URL` 配置 | 测试只断言“以 `settings.BACKEND_URL` 开头”，不写死域名 |
| R4 | 未来新增字段会与“精确字段集合”测试冲突 | 这是有意的契约变更信号：新增字段必须同步更新 `contracts.yaml` 与测试 |
| R5 | 只补测试、不改生产代码，可能被质疑“不算重构” | T4 的候选任务明确是“补充契约测试”；在 MR 中说明这是行为保持型（behavior-preserving）变更 |

## 5. 验证策略

### 5.1 基线（重构前）

```bash
cd buildrun/docker/docker-compose/dev-env
task test -- tests/users/test_serializers.py
```

记录通过用例数与耗时；若该命令无法运行，先解决环境问题，不进入下一步。

### 5.2 新增契约测试

```bash
cd buildrun/docker/docker-compose/dev-env
task test -- tests/users/test_serializers.py \
  tests/users/test_user_serialization_contracts.py
```

要求全部通过；新增测试必须能在未修改生产代码的基线上通过（证明它们描述的是现状，而不是“为实现而写”）。

### 5.3 快照 diff

```bash
# 在 Tenzu 开发容器内
python scripts/serialization_snapshot.py --out /tmp/serialization-before.json
# 完成测试/文档变更后
python scripts/serialization_snapshot.py --out /tmp/serialization-after.json
diff -u /tmp/serialization-before.json /tmp/serialization-after.json
```

期望 diff 为空，证明变更没有改变序列化输出。

### 5.4 手工审查

- 检查新增测试是否只断言字段集合/别名/异常类型，而不依赖内部实现；
- 检查 `contracts.yaml` 的字段与 `model_dump()` 实际输出逐项对应；
- 运行 `/validate-structured-docs`，确认 YAML 与代码现状一致。

## 6. 交付物与验收

| 交付物 | 内容 | 验收 |
| --- | --- | --- |
| 交付物 1 | 本文件 `REFACTOR-SCOPE.md`（≤2 页） | 范围清晰、有证据、有验证策略 |
| 交付物 2 | 基线日志 + YAML diff | 基线测试通过；YAML 与代码一致 |
| 交付物 3 | Git MR：测试 + YAML + 快照脚本 | MR 描述逐条对应本文件第 5 节 |
| 交付物 4 | 个人反思报告 1,500–2,000 字 | 引用真实 Agent 会话与测试记录 |

## 7. 待确认

- Q1：`task test` 在你们的环境里是否可用？若不可用，改用 `pytest` 的具体命令是什么？
- Q2：`UserNestedSerializer` 的 `email` 是否对所有消费者都应暴露？若某个接口不应返回 email，需要新增单独的契约。
- Q3：是否允许把 `scripts/serialization_snapshot.py` 放进仓库根 `scripts/`？若仓库有固定脚本目录，请调整路径。
- Q4：MR 的目标分支是 `main` 还是课程指定分支？
