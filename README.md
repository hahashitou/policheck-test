# PoliCheck Function App

一个用于验证 PoliCheck 服务接入的 Azure Functions（Python）项目。

## 1. 项目背景与作用

PoliCheck 服务目前**只支持 MSI + FIC（Managed Identity + Federated Identity Credential）**这一种认证方式获取 token，**不允许**使用 `az login` 等本地登录方式。因此：

- 认证依赖 Azure 上的托管标识（Managed Identity），**必须把服务部署到 Azure 才能真正验证**，本地跑不通认证流程。
- 本项目做成一个 **Azure Function App**，对外暴露两个 HTTP 接口，部署后即可通过普通 HTTP 请求访问：

| 接口 | 方法 | 路由 | 作用 |
| --- | --- | --- | --- |
| 获取 token | `GET` | `/api/policheck/token` | 通过 MSI + FIC 换取 PoliCheck 的访问 token，并返回 token、scope、过期时间等信息（便于调试验证认证链路） |
| 扫描 | `POST` | `/api/policheck/scan` | 用换取的 token 调用 PoliCheck 的 `/api/scan`，把待检测内容发给下游并返回结果 |


### 认证流程简述

```
Managed Identity (UMI)
  └─(1) get_token: api://AzureADTokenExchange/.default   → 得到 assertion
        └─(2) ClientAssertionCredential 用 assertion 换取
              scope = api://<POLICHECK_CLIENT_ID>/.default 的 App token
              └─(3) 用该 token 调用 PoliCheck /api/scan
```

token 的缓存与过期刷新由 `azure-identity` 的 `ClientAssertionCredential.get_token()` 自动处理（详见 [`policheck_helpers.py`](policheck_helpers.py)）。

## 2. 用到的 Azure 资源 & 自行部署步骤

### 需要的资源

| 资源 | 用到的值 | 目前使用的是| 实际项目要用的是|
| --- | --- |---|---|
| **App Registration** | Client ID 即 `APP_CLIENT_ID` | psotgo-backend-api| psotgo-backend-api|
| **User Assigned Managed Identity (UMI)** | Client ID 即 `MANAGED_IDENTITY_CLIENT_ID`|policheck-test-uami （PSOT Go订阅，rg-ai-pr-review-junting 资源组） | svc-psotgo-api |
| **Federated Identity Credential (FIC)** | N/A|policheck-test-uami-fic|svc-psotgo-api-fic|
| **Azure Function App** | N/A | func-policheck-junting-9693| 待定|



### 应用设置（App Settings）

参考 [`local.settings.sample.json`](local.settings.sample.json)，部署到 Function App 后需在 **Configuration** 中配置以下变量：

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `TENANT_ID` | ✅ | 你的 Azure AD tenant ID |
| `APP_CLIENT_ID` | ✅ | App Registration 的 Client ID |
| `MANAGED_IDENTITY_CLIENT_ID` | ✅ | 用户分配托管标识的 Client ID |
| `POLICHECK_CLIENT_ID` | ✅ | 4e17a553-c916-4ff5-9620-75b0d96662d3（用于组装 scope `api://<id>/.default`） |
| `POLICHECK_API_BASE_URL` | ✅ | PoliCheck API 基础地址，`https://msloc.polichecksvc.microsoft.com` |

### PoliCheck API 地址与请求结构

- **请求头：** 
    - `Authorization: Bearer <token>`
    - `Content-Type: application/json`
    - `RequestSource: PSOTGO Service`
    - `CorrelationId: <uuid>` （可选）
    
- **请求体结构**：

```json
{
  "CultureName": "French",
  "Severity": 15,
  "TermClass": 63,
  "SearchStrings": ["String 1", "String Taiwan 2"],
  "Products": ["Product1-Team1"]
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `CultureName` | string | 非空字符串 |
| `Severity` | int | 整数 |
| `TermClass` | int | 整数 |
| `SearchStrings` | string[] | 非空字符串数组 |
| `Products` | string[] | 非空字符串数组 |

### 部署步骤

```powershell
./publish.ps1 -FunctionAppName <your-function-app-name>
```
可选参数 `-NoBuild` 跳过远端构建、`-ProjectPath` 指定项目路径。

## 3. 部署后用本地脚本验证接口

部署完成后，用仓库里的两个 Python 脚本发起真实请求来验证（仅依赖标准库，无需额外安装）。

### 验证 token 接口

```powershell
python verify_token_api.py
```

- 请求 `GET /api/policheck/token`
- 成功（HTTP 200）会打印完整 access_token；输出 `Overall: PASS` 表示认证链路（MSI + FIC → PoliCheck token）打通。

### 验证 scan 接口

```powershell
python verify_scan_api.py
```

- 请求 `POST /api/policheck/scan`，使用脚本内置的 `SCAN_PAYLOAD`
- 打印下游返回的扫描结果；`--strict` 参数要求必须 2xx 才算通过。

