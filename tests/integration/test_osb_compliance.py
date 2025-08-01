"""Integration tests for OSB API specification compliance."""

import pytest
import json
import jsonschema
from typing import Dict, Any

from app.config import Config


class TestOSBCompliance:
    """Tests to verify OSB API specification compliance."""
    
    def test_catalog_schema_compliance(self, flask_client, osb_api_headers):
        """Test catalog response complies with OSB schema."""
        response = flask_client.get('/v2/catalog', headers=osb_api_headers)
        assert response.status_code == 200
        
        catalog = json.loads(response.data)
        
        # Basic OSB catalog schema validation
        catalog_schema = {
            "type": "object",
            "required": ["services"],
            "properties": {
                "services": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["id", "name", "description", "bindable", "plans"],
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "description": {"type": "string"},
                            "bindable": {"type": "boolean"},
                            "instances_retrievable": {"type": "boolean"},
                            "bindings_retrievable": {"type": "boolean"},
                            "allow_context_updates": {"type": "boolean"},
                            "plan_updateable": {"type": "boolean"},
                            "tags": {"type": "array", "items": {"type": "string"}},
                            "metadata": {"type": "object"},
                            "plans": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "required": ["id", "name", "description"],
                                    "properties": {
                                        "id": {"type": "string"},
                                        "name": {"type": "string"},
                                        "description": {"type": "string"},
                                        "free": {"type": "boolean"},
                                        "bindable": {"type": "boolean"},
                                        "plan_updateable": {"type": "boolean"},
                                        "metadata": {"type": "object"},
                                        "schemas": {"type": "object"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        
        # Validate against schema
        try:
            jsonschema.validate(catalog, catalog_schema)
        except jsonschema.ValidationError as e:
            pytest.fail(f"Catalog schema validation failed: {e}")
    
    def test_provision_response_schema(
        self,
        flask_client,
        osb_api_headers,
        sample_provision_request,
        clean_docker_environment
    ):
        """Test provision response complies with OSB schema."""
        instance_id = "schema-test-instance"
        
        response = flask_client.put(
            f'/v2/service_instances/{instance_id}',
            data=json.dumps(sample_provision_request),
            headers=osb_api_headers
        )
        
        if response.status_code == 201:
            provision_data = json.loads(response.data)
            
            # OSB provision response schema
            provision_schema = {
                "type": "object",
                "properties": {
                    "dashboard_url": {"type": "string"},
                    "operation": {"type": "string"},
                    "metadata": {"type": "object"}
                }
            }
            
            try:
                jsonschema.validate(provision_data, provision_schema)
            except jsonschema.ValidationError as e:
                pytest.fail(f"Provision response schema validation failed: {e}")
            
            # Clean up
            flask_client.delete(
                f'/v2/service_instances/{instance_id}',
                query_string={
                    'service_id': Config.SERVICE_ID,
                    'plan_id': Config.PLAN_ID
                },
                headers=osb_api_headers
            )
    
    def test_error_response_schema(self, flask_client, osb_api_headers):
        """Test error responses comply with OSB schema."""
        # Trigger a validation error
        response = flask_client.put(
            '/v2/service_instances/error-test',
            data=json.dumps({
                "service_id": "invalid-service",
                "plan_id": Config.PLAN_ID
            }),
            headers=osb_api_headers
        )
        
        assert response.status_code == 400
        error_data = json.loads(response.data)
        
        # OSB error response schema
        error_schema = {
            "type": "object",
            "required": ["error", "description"],
            "properties": {
                "error": {"type": "string"},
                "description": {"type": "string"}
            }
        }
        
        try:
            jsonschema.validate(error_data, error_schema)
        except jsonschema.ValidationError as e:
            pytest.fail(f"Error response schema validation failed: {e}")
    
    def test_required_headers(self, flask_client):
        """Test required OSB headers are present."""
        response = flask_client.get('/v2/catalog')
        
        # OSB API version header should be present
        assert 'X-Broker-API-Version' in response.headers
        assert response.headers['X-Broker-API-Version'] == Config.OSB_API_VERSION
        
        # Content-Type should be application/json
        assert response.headers['Content-Type'] == 'application/json'
    
    def test_http_methods_compliance(self, flask_client, osb_api_headers):
        """Test HTTP methods comply with OSB specification."""
        
        # GET /v2/catalog should be supported
        response = flask_client.get('/v2/catalog', headers=osb_api_headers)
        assert response.status_code == 200
        
        # PUT /v2/service_instances/{instance_id} should be supported
        response = flask_client.put(
            '/v2/service_instances/method-test',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID
            }),
            headers=osb_api_headers
        )
        assert response.status_code in [201, 409]  # 201 for new, 409 if exists
        
        # DELETE /v2/service_instances/{instance_id} should be supported
        response = flask_client.delete(
            '/v2/service_instances/method-test',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers=osb_api_headers
        )
        assert response.status_code in [200, 404]  # 200 if exists, 404 if not found
        
        # POST should not be supported on catalog
        response = flask_client.post('/v2/catalog', headers=osb_api_headers)
        assert response.status_code == 405
    
    def test_parameter_validation_compliance(self, flask_client, osb_api_headers):
        """Test parameter validation follows OSB specification."""
        
        # Test missing service_id
        response = flask_client.put(
            '/v2/service_instances/param-test-1',
            data=json.dumps({
                "plan_id": Config.PLAN_ID
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test missing plan_id
        response = flask_client.put(
            '/v2/service_instances/param-test-2',
            data=json.dumps({
                "service_id": Config.SERVICE_ID
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test invalid service_id
        response = flask_client.put(
            '/v2/service_instances/param-test-3',
            data=json.dumps({
                "service_id": "non-existent-service",
                "plan_id": Config.PLAN_ID
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
        
        # Test invalid plan_id
        response = flask_client.put(
            '/v2/service_instances/param-test-4',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": "non-existent-plan"
            }),
            headers=osb_api_headers
        )
        assert response.status_code == 400
    
    def test_instance_id_validation(self, flask_client, osb_api_headers):
        """Test instance ID validation compliance."""
        
        # Test with valid instance IDs
        valid_ids = [
            "simple-id",
            "id-with-dashes",
            "id_with_underscores",
            "id123with456numbers",
            "a" * 50  # Long but valid ID
        ]
        
        for instance_id in valid_ids:
            response = flask_client.put(
                f'/v2/service_instances/{instance_id}',
                data=json.dumps({
                    "service_id": Config.SERVICE_ID,
                    "plan_id": Config.PLAN_ID
                }),
                headers=osb_api_headers
            )
            # Should not fail due to instance ID format
            assert response.status_code in [201, 409]
            
            # Clean up if created
            if response.status_code == 201:
                flask_client.delete(
                    f'/v2/service_instances/{instance_id}',
                    query_string={
                        'service_id': Config.SERVICE_ID,
                        'plan_id': Config.PLAN_ID
                    },
                    headers=osb_api_headers
                )
    
    def test_async_operation_headers(self, flask_client, osb_api_headers):
        """Test async operation headers (even though we don't use async operations)."""
        
        # OSB spec allows for async operations, but our implementation is synchronous
        # We should still handle the accepts_incomplete parameter gracefully
        
        response = flask_client.put(
            '/v2/service_instances/async-test',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID
            }),
            query_string={'accepts_incomplete': 'true'},
            headers=osb_api_headers
        )
        
        # Should work normally (we don't use async operations)
        assert response.status_code in [201, 409]
        
        # Clean up if created
        if response.status_code == 201:
            flask_client.delete(
                '/v2/service_instances/async-test',
                query_string={
                    'service_id': Config.SERVICE_ID,
                    'plan_id': Config.PLAN_ID
                },
                headers=osb_api_headers
            )
    
    def test_content_type_validation(self, flask_client):
        """Test content type validation for requests."""
        
        # Test with correct content type
        response = flask_client.put(
            '/v2/service_instances/content-type-test',
            data=json.dumps({
                "service_id": Config.SERVICE_ID,
                "plan_id": Config.PLAN_ID
            }),
            headers={
                'Content-Type': 'application/json',
                'X-Broker-API-Version': Config.OSB_API_VERSION
            }
        )
        assert response.status_code in [201, 409]
        
        # Test with incorrect content type
        response = flask_client.put(
            '/v2/service_instances/content-type-test-2',
            data='{"service_id": "test"}',
            headers={
                'Content-Type': 'text/plain',
                'X-Broker-API-Version': Config.OSB_API_VERSION
            }
        )
        assert response.status_code == 400
        
        # Clean up
        flask_client.delete(
            '/v2/service_instances/content-type-test',
            query_string={
                'service_id': Config.SERVICE_ID,
                'plan_id': Config.PLAN_ID
            },
            headers={'X-Broker-API-Version': Config.OSB_API_VERSION}
        )