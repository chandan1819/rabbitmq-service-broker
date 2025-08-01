# Postman Troubleshooting Guide - RabbitMQ OSB API

## 🔍 **Common Postman Errors & Solutions**

### **Error 1: CORS Policy Error (FIXED ✅)**
**Symptoms:** "The request is blocked because of the Cross-Origin Resource Sharing (CORS) policy"

**Status:** ✅ **RESOLVED** - Flask application now includes comprehensive CORS headers
**Action Required:** None - should work automatically with online Postman

### **Error 2: Connection Refused / Network Error**
**Symptoms:** "Could not get any response" or "Error: connect ECONNREFUSED"

**Solution:**
1. Verify OSB API is running:
   ```bash
   curl http://localhost:5001/v2/catalog
   ```
2. If not running, start it:
   ```bash
   python3 app.py --port 5001 &
   ```

### **Error 2: 404 Not Found**
**Symptoms:** `{"description":"The requested resource was not found","error":"NotFound"}`

**Common Causes:**
- Wrong URL path
- Missing `/v2/` in the path
- Incorrect instance ID format

**Solution:** Use exact URLs from examples below

### **Error 3: 400 Bad Request**
**Symptoms:** Validation errors or malformed request

**Common Causes:**
- Missing required headers
- Invalid JSON in request body
- Wrong service_id or plan_id

### **Error 4: 500 Internal Server Error**
**Symptoms:** Server error response

**Common Causes:**
- Docker not running
- Port conflicts
- Container creation failures

## ✅ **Working Postman Requests**

### **1. Test Connection (GET Catalog)**

**Method:** `GET`
**URL:** `http://localhost:5001/v2/catalog`
**Headers:**
```
Content-Type: application/json
X-Broker-API-Version: 2.16
```
**Body:** None

**Expected Status:** `200 OK`

### **2. Create RabbitMQ Instance (Provision)**

**Method:** `PUT`
**URL:** `http://localhost:5001/v2/service_instances/postman-test-cluster`
**Headers:**
```
Content-Type: application/json
X-Broker-API-Version: 2.16
```
**Body (raw JSON):**
```json
{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan",
  "organization_guid": "org-postman-test",
  "space_guid": "space-postman-test"
}
```

**Expected Status:** `201 Created`
**Expected Response:**
```json
{
  "dashboard_url": "http://localhost:15672",
  "metadata": {
    "amqp_port": 5672,
    "management_port": 15672,
    "credentials": {
      "username": "guest",
      "password": "guest"
    }
  }
}
```

### **3. Create Service Binding**

**Method:** `PUT`
**URL:** `http://localhost:5001/v2/service_instances/postman-test-cluster/service_bindings/postman-binding`
**Headers:**
```
Content-Type: application/json
X-Broker-API-Version: 2.16
```
**Body (raw JSON):**
```json
{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan"
}
```

**Expected Status:** `201 Created`

## 🛠️ **Step-by-Step Postman Setup**

### **Step 1: Create New Request**
1. Open Postman
2. Click "New" → "Request"
3. Name it "Create RabbitMQ Cluster"

### **Step 2: Configure Request**
1. **Method:** Select `PUT`
2. **URL:** Enter `http://localhost:5001/v2/service_instances/my-cluster-{{$randomInt}}`
3. **Headers:** Add these headers:
   - `Content-Type`: `application/json`
   - `X-Broker-API-Version`: `2.16`

### **Step 3: Set Request Body**
1. Click "Body" tab
2. Select "raw"
3. Choose "JSON" from dropdown
4. Paste this JSON:
```json
{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan",
  "organization_guid": "org-{{$randomUUID}}",
  "space_guid": "space-{{$randomUUID}}"
}
```

### **Step 4: Send Request**
1. Click "Send"
2. Check response status (should be 201)
3. Note the `dashboard_url` in response

## 🔧 **Postman Environment Setup**

Create a new environment with these variables:

| Variable | Value |
|----------|-------|
| `base_url` | `http://localhost:5001` |
| `service_id` | `rabbitmq-service` |
| `plan_id` | `small-plan` |
| `api_version` | `2.16` |

Then use variables in your requests:
- URL: `{{base_url}}/v2/service_instances/my-cluster`
- Headers: `X-Broker-API-Version: {{api_version}}`

## 🚨 **If You're Still Getting Errors**

### **Check 1: API Status**
```bash
curl -v http://localhost:5001/v2/catalog
```

### **Check 2: Docker Status**
```bash
docker ps
```

### **Check 3: Port Availability**
```bash
lsof -i :5001
```

### **Check 4: Create Test Instance via cURL**
```bash
curl -X PUT http://localhost:5001/v2/service_instances/curl-test \
  -H "Content-Type: application/json" \
  -H "X-Broker-API-Version: 2.16" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan",
    "organization_guid": "org-test",
    "space_guid": "space-test"
  }'
```

## 📋 **Postman Collection JSON**

Import this collection directly into Postman:

```json
{
  "info": {
    "name": "RabbitMQ OSB API",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "item": [
    {
      "name": "Get Catalog",
      "request": {
        "method": "GET",
        "header": [
          {
            "key": "Content-Type",
            "value": "application/json"
          },
          {
            "key": "X-Broker-API-Version",
            "value": "2.16"
          }
        ],
        "url": {
          "raw": "http://localhost:5001/v2/catalog",
          "protocol": "http",
          "host": ["localhost"],
          "port": "5001",
          "path": ["v2", "catalog"]
        }
      }
    },
    {
      "name": "Create RabbitMQ Instance",
      "request": {
        "method": "PUT",
        "header": [
          {
            "key": "Content-Type",
            "value": "application/json"
          },
          {
            "key": "X-Broker-API-Version",
            "value": "2.16"
          }
        ],
        "body": {
          "mode": "raw",
          "raw": "{\n  \"service_id\": \"rabbitmq-service\",\n  \"plan_id\": \"small-plan\",\n  \"organization_guid\": \"org-postman\",\n  \"space_guid\": \"space-postman\"\n}"
        },
        "url": {
          "raw": "http://localhost:5001/v2/service_instances/postman-cluster-{{$randomInt}}",
          "protocol": "http",
          "host": ["localhost"],
          "port": "5001",
          "path": ["v2", "service_instances", "postman-cluster-{{$randomInt}}"]
        }
      }
    }
  ]
}
```

## 💡 **Pro Tips**

1. **Use Postman Console** (View → Show Postman Console) to see detailed request/response logs
2. **Enable SSL certificate verification** in Postman settings if needed
3. **Use environment variables** for reusable values
4. **Add tests** to validate responses automatically
5. **Save successful requests** to a collection for reuse

## 🎯 **Quick Test**

Try this simple test first:
1. Open Postman
2. Create new GET request
3. URL: `http://localhost:5001/v2/catalog`
4. Add header: `X-Broker-API-Version: 2.16`
5. Send request
6. Should get 200 OK with service catalog

If this works, the API is fine and the issue is with your specific request configuration.