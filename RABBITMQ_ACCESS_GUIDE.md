# How to Access RabbitMQ Clusters - Complete Guide

This guide shows you how to access and manage RabbitMQ instances created through the OSB API.

## 🐰 **RabbitMQ Instance Access Methods**

### **1. Web Management Interface (Recommended)**

Each RabbitMQ instance gets its own management web interface:

#### **Step 1: Create a RabbitMQ Instance**
```bash
# First, make sure the OSB API is running
python3 app.py

# In another terminal, create a service instance
curl -X PUT http://localhost:5000/v2/service_instances/my-rabbitmq-1 \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  }'
```

#### **Step 2: Get the Management URL**
The response will include the dashboard URL:
```json
{
  "dashboard_url": "http://localhost:15673"
}
```

#### **Step 3: Access the Web Interface**
1. Open your browser
2. Go to the dashboard URL (e.g., `http://localhost:15673`)
3. Login with default credentials:
   - **Username:** `guest`
   - **Password:** `guest`

### **2. Direct Container Access**

#### **Find Your RabbitMQ Container**
```bash
# List all RabbitMQ containers
docker ps --filter "name=osb-rabbitmq"

# Example output:
# CONTAINER ID   IMAGE                   COMMAND                  CREATED         STATUS         PORTS                                                                                        NAMES
# abc123def456   rabbitmq:3-management   "docker-entrypoint.s…"   2 minutes ago   Up 2 minutes   4369/tcp, 5671/tcp, 0.0.0.0:15673->15672/tcp, 25672/tcp, 0.0.0.0:5673->5672/tcp   osb-rabbitmq-my-rabbitmq-1
```

#### **Access Container Shell**
```bash
# Replace 'abc123def456' with your actual container ID
docker exec -it abc123def456 bash

# Or use container name
docker exec -it osb-rabbitmq-my-rabbitmq-1 bash
```

### **3. Command Line Tools**

#### **Using rabbitmqctl (Inside Container)**
```bash
# Access container
docker exec -it osb-rabbitmq-my-rabbitmq-1 bash

# Inside container - check status
rabbitmqctl status

# List queues
rabbitmqctl list_queues

# List exchanges
rabbitmqctl list_exchanges

# List users
rabbitmqctl list_users
```

#### **Using rabbitmqadmin (Download Required)**
```bash
# Download rabbitmqadmin from your instance
curl -O http://localhost:15673/cli/rabbitmqadmin

# Make it executable
chmod +x rabbitmqadmin

# Use it (replace port with your instance's port)
./rabbitmqadmin -H localhost -P 15673 -u guest -p guest list queues
```

## 🔌 **Connection Details**

### **AMQP Connection (For Applications)**

When you create a service binding, you get connection details:

```bash
# Create a service binding
curl -X PUT http://localhost:5000/v2/service_instances/my-rabbitmq-1/service_bindings/binding-1 \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan"
  }'
```

**Response includes connection credentials:**
```json
{
  "credentials": {
    "uri": "amqp://guest:guest@localhost:5673",
    "username": "guest",
    "password": "guest",
    "hostname": "localhost",
    "port": 5673,
    "management_port": 15673,
    "management_url": "http://localhost:15673"
  }
}
```

### **Connection Parameters**
- **Protocol:** AMQP 0.9.1
- **Default Username:** `guest`
- **Default Password:** `guest`
- **AMQP Port:** Dynamic (e.g., 5673, 5674, etc.)
- **Management Port:** Dynamic (e.g., 15673, 15674, etc.)

## 🔍 **Finding Your Instance Information**

### **Method 1: Check Running Containers**
```bash
# List all RabbitMQ containers with details
docker ps --filter "name=osb-rabbitmq" --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"
```

### **Method 2: Check Container Logs**
```bash
# View container logs to see startup information
docker logs osb-rabbitmq-my-rabbitmq-1

# Follow logs in real-time
docker logs -f osb-rabbitmq-my-rabbitmq-1
```

### **Method 3: Use OSB API Health Check**
```bash
# Check OSB API health (shows active instances)
python3 app.py --health-check
```

## 📊 **Management Interface Features**

Once you access the web interface, you can:

### **Overview Tab**
- View cluster status and statistics
- Monitor message rates
- Check node information

### **Connections Tab**
- See active client connections
- Monitor connection details
- Close connections if needed

### **Channels Tab**
- View active channels
- Monitor channel statistics
- Manage channel operations

### **Exchanges Tab**
- List all exchanges
- Create new exchanges
- Publish test messages

### **Queues Tab**
- View all queues and their statistics
- Create new queues
- Purge or delete queues
- Get messages from queues

### **Admin Tab**
- Manage users and permissions
- Configure virtual hosts
- Set policies and limits

## 🛠️ **Common Management Tasks**

### **Create a Queue**
```bash
# Via web interface: Queues tab → Add a new queue
# Via rabbitmqctl:
docker exec osb-rabbitmq-my-rabbitmq-1 rabbitmqctl declare queue name=my-queue durable=true
```

### **Publish a Test Message**
```bash
# Via web interface: Exchanges tab → Publish message
# Via command line:
docker exec osb-rabbitmq-my-rabbitmq-1 rabbitmqctl publish exchange="" routing_key="my-queue" payload="Hello World"
```

### **Monitor Queue Depth**
```bash
# Via web interface: Queues tab
# Via command line:
docker exec osb-rabbitmq-my-rabbitmq-1 rabbitmqctl list_queues name messages
```

## 🔐 **Security Considerations**

### **Default Credentials**
- **Username:** `guest`
- **Password:** `guest`
- **Note:** These are default credentials for development only

### **Production Security**
For production use, consider:
1. Changing default credentials
2. Creating specific users with limited permissions
3. Using SSL/TLS connections
4. Restricting network access

### **Change Default Password**
```bash
# Access container
docker exec -it osb-rabbitmq-my-rabbitmq-1 bash

# Inside container
rabbitmqctl change_password guest new_secure_password
```

## 🚨 **Troubleshooting**

### **Can't Access Management Interface**
1. **Check if container is running:**
   ```bash
   docker ps --filter "name=osb-rabbitmq"
   ```

2. **Check port mapping:**
   ```bash
   docker port osb-rabbitmq-my-rabbitmq-1
   ```

3. **Check container logs:**
   ```bash
   docker logs osb-rabbitmq-my-rabbitmq-1
   ```

### **Connection Refused**
1. **Verify the correct port** from the service binding response
2. **Check if RabbitMQ is fully started** (may take 30-60 seconds)
3. **Ensure Docker container is running**

### **Authentication Failed**
1. **Use default credentials:** `guest/guest`
2. **Check if credentials were changed**
3. **Verify user permissions**

## 📝 **Example: Complete Workflow**

Here's a complete example of creating and accessing a RabbitMQ instance:

```bash
# 1. Start the OSB API
python3 app.py &

# 2. Create a service instance
curl -X PUT http://localhost:5000/v2/service_instances/test-rmq \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  }'

# 3. Create a service binding to get connection details
curl -X PUT http://localhost:5000/v2/service_instances/test-rmq/service_bindings/test-binding \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "rabbitmq-service",
    "plan_id": "small-plan"
  }'

# 4. Check the running container
docker ps --filter "name=osb-rabbitmq-test-rmq"

# 5. Access the management interface
# Open browser to the dashboard_url from step 2 response
# Login with guest/guest

# 6. Test AMQP connection using the credentials from step 3
```

This gives you complete access to your RabbitMQ instances created through the OSB API!