# RabbitMQ OSB API - Postman Collection Guide

This guide shows you how to create and manage RabbitMQ clusters using Postman with the OSB API.

## 🚀 **Quick Setup**

### **Important: Online vs Desktop Postman**

**🌐 Online Postman Users:** Cannot access `localhost` directly. Use the ngrok solution below.  
**💻 Desktop Postman Users:** Can access `localhost` directly.

### **Base URL Configuration**
- **Local API (Desktop Postman)**: `http://localhost:5001`
- **Public API (Online Postman)**: `https://ce0a77123cc7.ngrok-free.app` (via ngrok)
- **API Version**: `2.16`

## 🔧 **Setup for Online Postman Users**

If you're using online Postman (web version), you need to expose your local API:

### **Step 1: Start ngrok Tunnel**
```bash
# In a new terminal, run:
ngrok http 5001
```

### **Step 2: Get Your Public URL**
- Copy the `https://` URL from ngrok output
- Example: `https://ce0a77123cc7.ngrok-free.app`

### **Step 3: Required Headers for Online Postman**
```
Content-Type: application/json
X-Broker-API-Version: 2.16
ngrok-skip-browser-warning: true
```

## 📋 **Postman Collection - RabbitMQ OSB API**

### **1. Get Service Catalog**

#### **Desktop Postman:**
- **Method**: `GET`
- **URL**: `http://localhost:5001/v2/catalog`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ```

#### **Online Postman:**
- **Method**: `GET`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/catalog`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ngrok-skip-browser-warning: true
  ```

**Expected Response:**
```json
{
  "services": [
    {
      "id": "rabbitmq-service",
      "name": "RabbitMQ",
      "description": "RabbitMQ message broker service",
      "bindable": false,
      "plans": [
        {
          "id": "small-plan",
          "name": "small",
          "description": "Small RabbitMQ instance suitable for development and testing",
          "free": true
        }
      ]
    }
  ]
}
```

### **2. Create RabbitMQ Instance (Provision)**

#### **Desktop Postman:**
- **Method**: `PUT`
- **URL**: `http://localhost:5001/v2/service_instances/{{instance_id}}`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ```

#### **Online Postman:**
- **Method**: `PUT`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/service_instances/{{instance_id}}`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ngrok-skip-browser-warning: true
  ```

**Request Body (Both):**
```json
{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan",
  "organization_guid": "org-{{$randomUUID}}",
  "space_guid": "space-{{$randomUUID}}",
  "parameters": {
    "management_port": 15675,
    "amqp_port": 5675
  }
}
```

**Path Variables:**
- `instance_id`: Your unique instance identifier (e.g., `my-rabbitmq-cluster-1`)

**⚠️ Port Management:**
- Use different ports for each cluster to avoid conflicts
- Currently used ports: 15672, 15673, 15674
- Next available: 15675, 15676, etc.

**Expected Response:**
```json
{
  "dashboard_url": "http://localhost:15675",
  "metadata": {
    "amqp_port": 5675,
    "container_id": "abc123...",
    "container_name": "osb-rabbitmq-my-rabbitmq-cluster-1",
    "management_port": 15675,
    "credentials": {
      "username": "guest",
      "password": "guest",
      "amqp_url": "amqp://guest:guest@localhost:5675/",
      "management_url": "http://localhost:15675"
    }
  },
  "operation": "provision-my-rabbitmq-cluster-1"
}
```

### **3. Create Service Binding**

#### **Desktop Postman:**
- **Method**: `PUT`
- **URL**: `http://localhost:5001/v2/service_instances/{{instance_id}}/service_bindings/{{binding_id}}`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ```

#### **Online Postman:**
- **Method**: `PUT`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/service_instances/{{instance_id}}/service_bindings/{{binding_id}}`
- **Headers**: 
  ```
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ngrok-skip-browser-warning: true
  ```

**Request Body:**
```json
{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan",
  "bind_resource": {
    "app_guid": "app-{{$randomUUID}}"
  }
}
```

**Path Variables:**
- `instance_id`: Your RabbitMQ instance ID
- `binding_id`: Unique binding identifier (e.g., `my-app-binding`)

**Expected Response:**
```json
{
  "credentials": {
    "uri": "amqp://guest:guest@localhost:5675",
    "username": "guest",
    "password": "guest",
    "hostname": "localhost",
    "port": 5675,
    "management_port": 15675,
    "management_url": "http://localhost:15675"
  }
}
```

### **4. Get Service Instance Details**

#### **Desktop Postman:**
- **Method**: `GET`
- **URL**: `http://localhost:5001/v2/service_instances/{{instance_id}}`

#### **Online Postman:**
- **Method**: `GET`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/service_instances/{{instance_id}}`

**Headers (Both):**
```
Content-Type: application/json
X-Broker-API-Version: 2.16
ngrok-skip-browser-warning: true  (Online Postman only)
```

### **5. Delete Service Binding**

#### **Desktop Postman:**
- **Method**: `DELETE`
- **URL**: `http://localhost:5001/v2/service_instances/{{instance_id}}/service_bindings/{{binding_id}}`

#### **Online Postman:**
- **Method**: `DELETE`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/service_instances/{{instance_id}}/service_bindings/{{binding_id}}`

**Headers & Query Parameters (Both):**
```
Headers:
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ngrok-skip-browser-warning: true  (Online Postman only)

Query Parameters:
  service_id: rabbitmq-service
  plan_id: small-plan
```

### **6. Delete RabbitMQ Instance (Deprovision)**

#### **Desktop Postman:**
- **Method**: `DELETE`
- **URL**: `http://localhost:5001/v2/service_instances/{{instance_id}}`

#### **Online Postman:**
- **Method**: `DELETE`
- **URL**: `https://ce0a77123cc7.ngrok-free.app/v2/service_instances/{{instance_id}}`

**Headers & Query Parameters (Both):**
```
Headers:
  Content-Type: application/json
  X-Broker-API-Version: 2.16
  ngrok-skip-browser-warning: true  (Online Postman only)

Query Parameters:
  service_id: rabbitmq-service
  plan_id: small-plan
```

## 🔧 **Postman Environment Variables**

### **For Desktop Postman:**
```json
{
  "name": "RabbitMQ OSB API - Local",
  "values": [
    {
      "key": "base_url",
      "value": "http://localhost:5001",
      "enabled": true
    },
    {
      "key": "api_version",
      "value": "2.16",
      "enabled": true
    },
    {
      "key": "service_id",
      "value": "rabbitmq-service",
      "enabled": true
    },
    {
      "key": "plan_id",
      "value": "small-plan",
      "enabled": true
    },
    {
      "key": "instance_id",
      "value": "desktop-cluster-{{$randomInt}}",
      "enabled": true
    },
    {
      "key": "binding_id",
      "value": "desktop-binding-{{$randomInt}}",
      "enabled": true
    }
  ]
}
```

### **For Online Postman:**
```json
{
  "name": "RabbitMQ OSB API - Online",
  "values": [
    {
      "key": "base_url",
      "value": "https://ce0a77123cc7.ngrok-free.app",
      "enabled": true
    },
    {
      "key": "api_version",
      "value": "2.16",
      "enabled": true
    },
    {
      "key": "service_id",
      "value": "rabbitmq-service",
      "enabled": true
    },
    {
      "key": "plan_id",
      "value": "small-plan",
      "enabled": true
    },
    {
      "key": "instance_id",
      "value": "online-cluster-{{$randomInt}}",
      "enabled": true
    },
    {
      "key": "binding_id",
      "value": "online-binding-{{$randomInt}}",
      "enabled": true
    }
  ]
}
```

## 📝 **Step-by-Step: Create New Cluster**

### **Step 1: Import Collection**
1. Open Postman
2. Click "Import" 
3. Create a new collection called "RabbitMQ OSB API"
4. Add the requests above

### **Step 2: Set Environment**
1. Create environment with variables above
2. Select the environment in Postman

### **Step 3: Create Your First Cluster**

1. **Get Catalog** (Optional - to verify API is working)
   - Send GET request to `/v2/catalog`

2. **Create Instance**
   - Send PUT request to `/v2/service_instances/my-test-cluster`
   - Use the request body from example above
   - Note the `dashboard_url` in response

3. **Create Binding** (Optional - for connection details)
   - Send PUT request to `/v2/service_instances/my-test-cluster/service_bindings/my-binding`

4. **Access Your Cluster**
   - Open the `dashboard_url` from step 2 in your browser
   - Login with `guest/guest`

## 🎯 **Example: Complete Workflow**

### **For Online Postman Users:**

#### **Request 1: Create Instance**
```
PUT https://ce0a77123cc7.ngrok-free.app/v2/service_instances/production-rabbitmq-01
Content-Type: application/json
X-Broker-API-Version: 2.16
ngrok-skip-browser-warning: true

{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan",
  "organization_guid": "org-production",
  "space_guid": "space-messaging",
  "parameters": {
    "management_port": 15676,
    "amqp_port": 5676
  }
}
```

#### **Response:**
```json
{
  "dashboard_url": "http://localhost:15676",
  "metadata": {
    "amqp_port": 5676,
    "management_port": 15676,
    "credentials": {
      "username": "guest",
      "password": "guest",
      "management_url": "http://localhost:15676"
    }
  }
}
```

#### **Request 2: Create Binding**
```
PUT https://ce0a77123cc7.ngrok-free.app/v2/service_instances/production-rabbitmq-01/service_bindings/app-binding
Content-Type: application/json
X-Broker-API-Version: 2.16
ngrok-skip-browser-warning: true

{
  "service_id": "rabbitmq-service",
  "plan_id": "small-plan"
}
```

### **For Desktop Postman Users:**
Replace the ngrok URL with `http://localhost:5001` and remove the `ngrok-skip-browser-warning` header.

## 🔍 **Troubleshooting**

### **Online Postman Issues:**

1. **"Could not get any response" / Connection Error**
   - **Cause**: Online Postman cannot access localhost
   - **Solution**: Use ngrok tunnel (see setup above)

2. **ngrok Browser Warning**
   - **Cause**: ngrok shows warning page
   - **Solution**: Add header `ngrok-skip-browser-warning: true`

3. **ngrok Tunnel Expired**
   - **Cause**: Free ngrok tunnels expire after 2 hours
   - **Solution**: Restart ngrok and update the URL

### **Common Issues (Both):**

1. **Port Already Allocated Error**
   - **Cause**: Trying to use ports already in use
   - **Solution**: Use different ports (15675, 15676, etc.)

2. **404 Not Found**
   - Check the OSB API is running on port 5001
   - Verify the URL path is correct

3. **500 Internal Server Error**
   - Check Docker is running
   - Verify no port conflicts

### **Verification Commands:**
```bash
# Check if OSB API is running
curl http://localhost:5001/v2/catalog

# Check ngrok tunnel (for online Postman)
curl https://ce0a77123cc7.ngrok-free.app/v2/catalog

# Check Docker containers
docker ps --filter "name=osb-rabbitmq"

# Check specific container logs
docker logs osb-rabbitmq-{instance-id}

# Check used ports
docker ps --filter "name=osb-rabbitmq" --format "table {{.Names}}\t{{.Ports}}"
```

### **Current Active Clusters:**
- **Port 15672**: demo-rabbitmq
- **Port 15673**: postman-cluster-01  
- **Port 15674**: ngrok-test-cluster
- **Available**: 15675, 15676, 15677, etc.

## 📊 **Postman Tests**

Add these test scripts to your Postman requests:

### **For Provision Request:**
```javascript
pm.test("Status code is 201", function () {
    pm.response.to.have.status(201);
});

pm.test("Response has dashboard_url", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData).to.have.property('dashboard_url');
});

// Save dashboard URL for later use
var jsonData = pm.response.json();
pm.environment.set("dashboard_url", jsonData.dashboard_url);
```

### **For Binding Request:**
```javascript
pm.test("Status code is 201", function () {
    pm.response.to.have.status(201);
});

pm.test("Response has credentials", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData).to.have.property('credentials');
    pm.expect(jsonData.credentials).to.have.property('uri');
});
```

This guide gives you everything you need to create and manage RabbitMQ clusters using Postman with the OSB API!
## 🌐 **ng
rok Setup Guide**

### **Step 1: Install ngrok (if not installed)**
```bash
# macOS with Homebrew
brew install ngrok

# Or download from https://ngrok.com/download
```

### **Step 2: Start ngrok Tunnel**
```bash
# Start tunnel for port 5001
ngrok http 5001
```

### **Step 3: Copy Public URL**
Look for output like:
```
Forwarding    https://ce0a77123cc7.ngrok-free.app -> http://localhost:5001
```

### **Step 4: Update Postman Requests**
Replace `http://localhost:5001` with your ngrok URL in all requests.

### **Step 5: Add Required Header**
Add this header to all online Postman requests:
```
ngrok-skip-browser-warning: true
```

## 📱 **Quick Start for Online Postman**

1. **Start your local API:**
   ```bash
   python3 app.py --port 5001 &
   ```

2. **Start ngrok tunnel:**
   ```bash
   ngrok http 5001
   ```

3. **Test in online Postman:**
   - **Method**: GET
   - **URL**: `https://your-ngrok-url.ngrok-free.app/v2/catalog`
   - **Headers**: 
     ```
     Content-Type: application/json
     X-Broker-API-Version: 2.16
     ngrok-skip-browser-warning: true
     ```

4. **Create your first cluster:**
   - **Method**: PUT
   - **URL**: `https://your-ngrok-url.ngrok-free.app/v2/service_instances/my-first-cluster`
   - **Headers**: Same as above
   - **Body**:
     ```json
     {
       "service_id": "rabbitmq-service",
       "plan_id": "small-plan",
       "organization_guid": "org-test",
       "space_guid": "space-test",
       "parameters": {
         "management_port": 15675,
         "amqp_port": 5675
       }
     }
     ```

5. **Access your cluster:**
   - Open `http://localhost:15675` in your browser
   - Login with `guest/guest`

## 💡 **Pro Tips**

1. **Keep ngrok running** while using online Postman
2. **Use unique ports** for each cluster (15675, 15676, etc.)
3. **Save successful requests** to a Postman collection
4. **Use environment variables** for reusable values
5. **Check Docker containers** with `docker ps --filter "name=osb-rabbitmq"`

This updated guide now covers both online and desktop Postman usage with complete ngrok integration!