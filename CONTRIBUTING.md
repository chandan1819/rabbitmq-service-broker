# Contributing to RabbitMQ OSB Broker

Thank you for your interest in contributing to the RabbitMQ OSB Broker project! 

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- Docker Desktop
- Git

### Setup Development Environment

1. **Fork and Clone**
   ```bash
   git clone https://github.com/your-username/rabbitmq-osb-broker.git
   cd rabbitmq-osb-broker
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run Tests**
   ```bash
   python -m pytest tests/ -v
   ```

4. **Start Development Server**
   ```bash
   python app.py --port 5001
   ```

## 🛠️ Development Guidelines

### Code Style
- Follow PEP 8 Python style guidelines
- Use type hints where appropriate
- Write comprehensive docstrings
- Keep functions focused and small

### Testing
- Write unit tests for all new functionality
- Maintain test coverage above 85%
- Include integration tests for API endpoints
- Test Docker container operations

### Documentation
- Update README.md for new features
- Add API documentation for new endpoints
- Include usage examples
- Update troubleshooting guides

## 📝 Pull Request Process

1. **Create Feature Branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make Changes**
   - Write code following our guidelines
   - Add comprehensive tests
   - Update documentation

3. **Test Your Changes**
   ```bash
   # Run all tests
   python -m pytest tests/ -v --cov=app

   # Run integration tests
   python tests/integration/run_integration_tests.py
   ```

4. **Commit Changes**
   ```bash
   git add .
   git commit -m "feat: add your feature description"
   ```

5. **Push and Create PR**
   ```bash
   git push origin feature/your-feature-name
   ```

## 🐛 Bug Reports

When reporting bugs, please include:

- **Environment Details**: OS, Python version, Docker version
- **Steps to Reproduce**: Clear, numbered steps
- **Expected Behavior**: What should happen
- **Actual Behavior**: What actually happens
- **Logs**: Relevant error messages or logs
- **Screenshots**: If applicable

## 💡 Feature Requests

For new features, please provide:

- **Use Case**: Why is this feature needed?
- **Proposed Solution**: How should it work?
- **Alternatives**: Other approaches considered
- **Implementation**: Technical approach (if known)

## 🔍 Code Review Criteria

Pull requests will be reviewed for:

- **Functionality**: Does it work as intended?
- **Tests**: Are there adequate tests?
- **Documentation**: Is it properly documented?
- **Code Quality**: Follows style guidelines?
- **Performance**: No significant performance regression?
- **Security**: No security vulnerabilities?

## 📚 Resources

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker)
- [RabbitMQ Documentation](https://www.rabbitmq.com/documentation.html)
- [Docker SDK for Python](https://docker-py.readthedocs.io/)
- [Flask Documentation](https://flask.palletsprojects.com/)

## 🤝 Community

- Be respectful and inclusive
- Help others learn and grow
- Share knowledge and best practices
- Collaborate constructively

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

Thank you for contributing! 🎉