"""
Entity Extractor Module for CV Recruiter System

Provides structured data extraction from CVs and Job Descriptions using
OpenAI GPT-4o-mini with JSON mode (response_format).

Features:
- CandidateProfile extraction from raw CV text
- JDProfile parsing with dynamic weight adjustment
- Skill normalization to canonical taxonomy
- In-memory + disk caching to reduce API calls
- Graceful error handling with fallback defaults
"""

import os
import json
import hashlib
import time
from typing import Dict, List, Optional
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ---------------------------------------------------------------------------
# OpenAI client (lazy-loaded)
# ---------------------------------------------------------------------------
_openai_client = None

MODEL = "gpt-4o-mini"


def _get_client():
    """Lazy-initialize the OpenAI client."""
    global _openai_client
    if _openai_client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "OPENAI_API_KEY not found. Add it to your .env file."
            )
        _openai_client = OpenAI(api_key=api_key)
    return _openai_client


# ---------------------------------------------------------------------------
# Cache layer  (in-memory + optional disk persistence)
# ---------------------------------------------------------------------------
_cache: Dict[str, dict] = {}
# Put extraction cache in the root folder rather than inside backend/ to keep the backend directory clean,
# or we can put it in the backend folder. Let's make it relative to this file's parent directory.
_CACHE_DIR = Path(__file__).parent.parent / ".extraction_cache"


def _cache_key(prefix: str, text: str) -> str:
    return f"{prefix}_{hashlib.sha256(text.encode()).hexdigest()[:16]}"


def _load_from_disk(key: str) -> Optional[dict]:
    path = _CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def _save_to_disk(key: str, data: dict):
    _CACHE_DIR.mkdir(exist_ok=True)
    path = _CACHE_DIR / f"{key}.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_cached(prefix: str, text: str) -> Optional[dict]:
    key = _cache_key(prefix, text)
    if key in _cache:
        return _cache[key]
    disk = _load_from_disk(key)
    if disk is not None:
        _cache[key] = disk
    return disk


def set_cached(prefix: str, text: str, data: dict):
    key = _cache_key(prefix, text)
    _cache[key] = data
    _save_to_disk(key, data)


# ---------------------------------------------------------------------------
# Skill Normalization Taxonomy
# ---------------------------------------------------------------------------
SKILL_TAXONOMY: Dict[str, str] = {
    # Python variants
    "python3": "Python", "python 3": "Python", "py": "Python", "python2": "Python", "cpython": "Python", "ipython": "Python", "anaconda": "Python", "jupyter": "Python",
    # JavaScript variants
    "js": "JavaScript", "javascript": "JavaScript", "es6": "JavaScript", "ecmascript": "JavaScript", "es2015": "JavaScript", "vanilla js": "JavaScript", "node js": "Node.js", "nodejs": "Node.js",
    # TypeScript
    "ts": "TypeScript", "typescript": "TypeScript",
    # Java & JVM
    "java": "Java", "j2ee": "Java EE", "java ee": "Java EE", "jakarta ee": "Java EE", "spring": "Spring Framework", "spring boot": "Spring Boot", "hibernate": "Hibernate", "maven": "Maven", "gradle": "Gradle", "kotlin": "Kotlin", "scala": "Scala", "groovy": "Groovy", "clojure": "Clojure",
    # C/C++ & Systems
    "c++": "C++", "cpp": "C++", "c/c++": "C/C++", "visual c++": "C++", "c language": "C", "c programming": "C", "objective-c": "Objective-C", "rust": "Rust", "golang": "Go", "go lang": "Go", "go programming": "Go", "swift": "Swift", "zig": "Zig", "nim": "Nim",
    # C# & .NET
    "c#": "C#", "c-sharp": "C#", ".net": ".NET", "dotnet": ".NET", "asp.net": "ASP.NET", ".net core": ".NET Core", "entity framework": "Entity Framework", "wpf": "WPF", "xamarin": "Xamarin", "maui": "MAUI", "unity": "Unity",
    # Frontend - Core
    "html": "HTML", "html5": "HTML", "css": "CSS", "css3": "CSS", "sass": "SASS", "scss": "SASS", "less": "LESS", "stylus": "Stylus", "bem": "BEM", "post-css": "PostCSS",
    # Frontend - Frameworks & Libs
    "react": "React", "reactjs": "React", "react.js": "React", "preact": "Preact", "nextjs": "Next.js", "next.js": "Next.js", "remix": "Remix", "gatsby": "Gatsby",
    "angular": "Angular", "angularjs": "Angular", "angular 2+": "Angular", "rxjs": "RxJS", "ngrx": "NgRx",
    "vue": "Vue.js", "vuejs": "Vue.js", "vue.js": "Vue.js", "nuxt": "Nuxt.js", "nuxtjs": "Nuxt.js", "vuex": "Vuex", "pinia": "Pinia",
    "svelte": "Svelte", "sveltekit": "SvelteKit", "solidjs": "SolidJS", "alpinejs": "Alpine.js", "jquery": "jQuery",
    # Frontend - UI Libraries
    "tailwind": "Tailwind CSS", "tailwindcss": "Tailwind CSS", "bootstrap": "Bootstrap", "mui": "Material UI", "material-ui": "Material UI", "chakra ui": "Chakra UI", "ant design": "Ant Design", "shadcn": "shadcn/ui", "bulma": "Bulma", "foundation": "Foundation",
    # Backend - Web
    "django": "Django", "flask": "Flask", "fastapi": "FastAPI", "pyramid": "Pyramid", "tornado": "Tornado",
    "express": "Express.js", "expressjs": "Express.js", "nest": "NestJS", "nestjs": "NestJS", "fastify": "Fastify", "hapi": "hapi.js",
    "laravel": "Laravel", "symfony": "Symfony", "codeigniter": "CodeIgniter", "yii": "Yii", "php": "PHP",
    "rails": "Ruby on Rails", "ruby on rails": "Ruby on Rails", "sinatra": "Sinatra", "ruby": "Ruby",
    "phoenix": "Phoenix", "elixir": "Elixir", "gin": "Gin", "echo": "Echo", "fiber": "Fiber",
    # Database - SQL
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "psql": "PostgreSQL",
    "mysql": "MySQL", "mariadb": "MariaDB", "sqlite": "SQLite",
    "oracle": "Oracle DB", "oracle database": "Oracle DB",
    "sql server": "SQL Server", "mssql": "SQL Server", "ms sql": "SQL Server", "t-sql": "T-SQL",
    "pl/sql": "PL/SQL", "db2": "IBM DB2", "teradata": "Teradata",
    # Database - NoSQL
    "mongo": "MongoDB", "mongodb": "MongoDB",
    "redis": "Redis", "memcached": "Memcached",
    "cassandra": "Apache Cassandra", "hbase": "Apache HBase", "couchbase": "Couchbase", "couchdb": "CouchDB",
    "dynamodb": "DynamoDB", "cosmosdb": "Cosmos DB", "firestore": "Firebase Firestore", "rethinkdb": "RethinkDB", "neo4j": "Neo4j", "arangodb": "ArangoDB",
    # Cloud - Platforms
    "aws": "AWS", "amazon web services": "AWS", "lambda": "AWS Lambda", "s3": "AWS S3", "ec2": "AWS EC2", "rds": "AWS RDS", "fargate": "AWS Fargate", "iam": "AWS IAM",
    "gcp": "Google Cloud Platform", "google cloud": "Google Cloud Platform", "gae": "Google App Engine", "gke": "Google Kubernetes Engine", "bq": "BigQuery",
    "azure": "Microsoft Azure", "microsoft azure": "Microsoft Azure", "aks": "Azure Kubernetes Service", "app service": "Azure App Service",
    "heroku": "Heroku", "digitalocean": "DigitalOcean", "vercel": "Vercel", "netlify": "Netlify", "firebase": "Firebase", "supabase": "Supabase",
    # DevOps & Infrastructure
    "docker": "Docker", "containerization": "Containerization", "containers": "Containerization",
    "k8s": "Kubernetes", "kubernetes": "Kubernetes", "helm": "Helm", "istio": "Istio",
    "terraform": "Terraform", "pulumi": "Pulumi", "cloudformation": "CloudFormation", "bicep": "Bicep",
    "ansible": "Ansible", "puppet": "Puppet", "chef": "Chef", "saltstack": "SaltStack",
    "jenkins": "Jenkins", "circleci": "CircleCI", "travis ci": "Travis CI", "gitlab ci": "GitLab CI", "github actions": "GitHub Actions", "azure devops": "Azure DevOps", "bitbucket pipelines": "Bitbucket Pipelines",
    "ci/cd": "CI/CD", "cicd": "CI/CD", "ci cd": "CI/CD", "continuous integration": "CI/CD", "continuous deployment": "CI/CD",
    "nginx": "Nginx", "apache": "Apache HTTP Server", "traefik": "Traefik", "envoy": "Envoy",
    "prometheus": "Prometheus", "grafana": "Grafana", "elk stack": "ELK Stack", "splunk": "Splunk", "datadog": "Datadog", "new relic": "New Relic",
    # AI / Machine Learning
    "ai": "Artificial Intelligence", "artificial intelligence": "Artificial Intelligence",
    "ml": "Machine Learning", "machine learning": "Machine Learning",
    "dl": "Deep Learning", "deep learning": "Deep Learning",
    "neural networks": "Neural Networks", "cnn": "CNN", "rnn": "RNN", "lstm": "LSTM", "gan": "GAN", "transformers": "Transformers", "bert": "BERT", "gpt": "GPT", "llm": "Large Language Models",
    "tensorflow": "TensorFlow", "tf": "TensorFlow", "keras": "Keras", "pytorch": "PyTorch", "torch": "PyTorch", "jax": "JAX", "mxnet": "MXNet", "caffe": "Caffe",
    "scikit-learn": "Scikit-learn", "sklearn": "Scikit-learn", "xgboost": "XGBoost", "lightgbm": "LightGBM", "catboost": "CatBoost",
    "nlp": "NLP", "natural language processing": "NLP", "nltk": "NLTK", "spacy": "spaCy", "gensim": "Gensim", "huggingface": "Hugging Face",
    "computer vision": "Computer Vision", "cv": "Computer Vision", "opencv": "OpenCV", "yolo": "YOLO",
    "reinforcement learning": "Reinforcement Learning", "rl": "Reinforcement Learning", "openai gym": "OpenAI Gym",
    "mlops": "MLOps", "kubeflow": "Kubeflow", "mlflow": "MLflow", "dvc": "DVC", "bentoml": "BentoML",
    # Data Science & Analysis
    "data science": "Data Science", "data analysis": "Data Analysis", "data analytics": "Data Analysis", "data mining": "Data Mining", "statistical analysis": "Statistics", "statistics": "Statistics",
    "pandas": "Pandas", "numpy": "NumPy", "matplotlib": "Matplotlib", "seaborn": "Seaborn", "plotly": "Plotly", "bokeh": "Bokeh", "streamlit": "Streamlit",
    "tableau": "Tableau", "power bi": "Power BI", "powerbi": "Power BI", "looker": "Looker", "metabase": "Metabase", "superset": "Apache Superset",
    "excel": "Microsoft Excel", "google sheets": "Google Sheets", "vba": "VBA",
    "r programming": "R", "r lang": "R", "r-language": "R", "shiny": "Shiny", "tidyverse": "Tidyverse",
    # Big Data & Data Engineering
    "big data": "Big Data", "data engineering": "Data Engineering",
    "spark": "Apache Spark", "pyspark": "PySpark", "spark streaming": "Spark Streaming",
    "hadoop": "Apache Hadoop", "hdfs": "HDFS", "mapreduce": "MapReduce", "hive": "Apache Hive", "pig": "Apache Pig",
    "kafka": "Apache Kafka", "confluent": "Confluent", "pulsar": "Apache Pulsar", "rabbit mq": "RabbitMQ", "rabbitmq": "RabbitMQ", "activemq": "ActiveMQ",
    "airflow": "Apache Airflow", "prefect": "Prefect", "dagster": "Dagster", "nifi": "Apache NiFi", "luigi": "Luigi",
    "snowflake": "Snowflake", "databricks": "Databricks", "redshift": "Amazon Redshift", "bigquery": "Google BigQuery", "synapse": "Azure Synapse", "clickhouse": "ClickHouse", "druid": "Apache Druid", "pinot": "Apache Pinot",
    "dbt": "dbt", "fivetran": "Fivetran", "stitch": "Stitch",
    # QA & Testing
    "qa": "Quality Assurance", "quality assurance": "Quality Assurance", "software testing": "Software Testing",
    "unit testing": "Unit Testing", "integration testing": "Integration Testing", "e2e testing": "E2E Testing", "end to end testing": "E2E Testing", "regression testing": "Regression Testing", "smoke testing": "Smoke Testing", "uat": "UAT",
    "manual testing": "Manual Testing", "automation testing": "Automation Testing", "test automation": "Automation Testing",
    "selenium": "Selenium", "webdriver": "Selenium Webdriver", "cypress": "Cypress", "playwright": "Playwright", "puppeteer": "Puppeteer",
    "jest": "Jest", "mocha": "Mocha", "chai": "Chai", "enzyme": "Enzyme", "testing library": "React Testing Library",
    "pytest": "Pytest", "unittest": "unittest", "nose": "nose", "tox": "tox",
    "junit": "JUnit", "testng": "TestNG", "cucumber": "Cucumber", "gherkin": "Gherkin", "behave": "behave",
    "postman": "Postman", "insomnia": "Insomnia", "rest-assured": "REST Assured", "soapui": "SoapUI", "jmeter": "JMeter", "locust": "Locust", "k6": "k6",
    "testrail": "TestRail", "zephyr": "Zephyr", "browserstack": "BrowserStack", "saucelabs": "Sauce Labs",
    # Computer Engineering & Hardware
    "computer engineering": "Computer Engineering", "embedded systems": "Embedded Systems", "embedded c": "Embedded C", "rtos": "RTOS", "free-rtos": "FreeRTOS", "qnx": "QNX", "vxworks": "VxWorks",
    "microcontrollers": "Microcontrollers", "arduino": "Arduino", "raspberry pi": "Raspberry Pi", "rpi": "Raspberry Pi", "esp32": "ESP32", "stm32": "STM32", "pic": "PIC", "avr": "AVR",
    "verilog": "Verilog", "vhdl": "VHDL", "systemverilog": "SystemVerilog", "fpga": "FPGA", "asic": "ASIC", "rtl design": "RTL Design", "vivado": "Vivado", "quartus": "Quartus",
    "arm": "ARM Architecture", "x86": "x86 Architecture", "risc-v": "RISC-V", "mips": "MIPS",
    "iot": "IoT", "internet of things": "IoT", "mqtt": "MQTT", "coap": "CoAP", "zigbee": "Zigbee", "lorawan": "LoRaWAN",
    "robotics": "Robotics", "ros": "ROS", "ros2": "ROS 2", "moveit": "MoveIt", "gazebo": "Gazebo", "rviz": "RViz",
    "pld": "PLD", "pcb design": "PCB Design", "altium": "Altium Designer", "eagle pcb": "EAGLE PCB", "ki-cad": "KiCad", "spice": "SPICE", "matlab": "MATLAB", "simulink": "Simulink", "labview": "LabVIEW",
    # Version Control & Collaboration
    "git": "Git", "github": "GitHub", "gitlab": "GitLab", "bitbucket": "Bitbucket", "gitea": "Gitea", "svn": "SVN", "mercurial": "Mercurial", "perforce": "Perforce",
    "jira": "Jira", "confluence": "Confluence", "trello": "Trello", "asana": "Asana", "monday.com": "Monday.com", "slack": "Slack", "microsoft teams": "Teams", "zoom": "Zoom",
    # Misc & Soft Skills
    "rest": "REST APIs", "rest api": "REST APIs", "restful": "REST APIs", "soap": "SOAP", "web services": "Web Services",
    "graphql": "GraphQL", "apollo": "Apollo GraphQL", "grpc": "gRPC", "protocol buffers": "Protobuf", "thrift": "Apache Thrift",
    "agile": "Agile", "scrum": "Scrum", "kanban": "Kanban", "xp": "Extreme Programming", "safe": "SAFe", "lean": "Lean",
    "linux": "Linux", "unix": "Unix", "ubuntu": "Ubuntu", "debian": "Debian", "centos": "CentOS", "redhat": "RedHat", "fedora": "Fedora", "arch linux": "Arch Linux", "kali linux": "Kali Linux", "bash": "Bash", "zsh": "Zsh", "powershell": "PowerShell",
    "macos": "macOS", "windows": "Windows", "android": "Android", "ios": "iOS", "react native": "React Native", "flutter": "Flutter", "dart": "Dart", "ionic": "Ionic", "cordova": "Cordova", "phonegap": "PhoneGap",
    "docker-compose": "Docker Compose", "docker swarm": "Docker Swarm", "nomad": "Nomad", "vault": "Vault", "consul": "Consul", "boundary": "Boundary",
    "oauth": "OAuth", "oauth2": "OAuth 2.0", "jwt": "JWT", "saml": "SAML", "openid": "OpenID", "okta": "Okta", "auth0": "Auth0", "keycloak": "Keycloak",
    "web-security": "Web Security", "cybersecurity": "Cybersecurity", "pentesting": "Pentesting", "vulnerability assessment": "Vulnerability Assessment", "owasp": "OWASP", "firewalls": "Firewalls", "vpn": "VPN", "ids/ips": "IDS/IPS",
    "blockchain": "Blockchain", "ethereum": "Ethereum", "solidity": "Solidity", "smart contracts": "Smart Contracts", "bitcoin": "Bitcoin", "web3": "Web3",
    "ar/vr": "AR/VR", "augmented reality": "AR", "virtual reality": "VR", "xr": "XR", "unreal engine": "Unreal Engine", "godot": "Godot",
    "microservices": "Microservices", "soa": "SOA", "serverless": "Serverless", "event-driven architecture": "Event-Driven Architecture", "eda": "Event-Driven Architecture", "ddd": "Domain-Driven Design", "tdd": "TDD", "bdd": "BDD", "clean architecture": "Clean Architecture", "solid principles": "SOLID Principles", "design patterns": "Design Patterns",
    # Additional Web & Software Engineering
    "websockets": "WebSockets", "socket.io": "Socket.io", "signalr": "SignalR", "webrtc": "WebRTC", "wasm": "WebAssembly", "webassembly": "WebAssembly",
    "pwa": "Progressive Web Apps", "service workers": "Service Workers", "web workers": "Web Workers",
    "seo": "SEO", "sem": "SEM", "google analytics": "Google Analytics", "google search console": "Google Search Console",
    "wordpress": "WordPress", "drupal": "Drupal", "joomla": "Joomla", "magento": "Magento", "shopify": "Shopify", "webflow": "Webflow", "ghost": "Ghost CMS", "strapi": "Strapi", "contentful": "Contentful", "sanity": "Sanity.io",
    "electron": "Electron", "tauri": "Tauri", "capacitor": "Capacitor", "cordova": "Cordova", "phonegap": "PhoneGap",
    # Additional AI & Machine Learning
    "scipy": "SciPy", "statsmodels": "StatsModels", "feature engineering": "Feature Engineering", "hyperparameter tuning": "Hyperparameter Tuning", "cross validation": "Cross Validation", "data augmentation": "Data Augmentation",
    "transfer learning": "Transfer Learning", "fine-tuning": "Fine-tuning", "prompt engineering": "Prompt Engineering", "langchain": "LangChain", "llama-index": "LlamaIndex", "pinecone": "Pinecone", "weaviate": "Weaviate", "milvus": "Milvus", "chromadb": "ChromaDB",
    "onnx": "ONNX", "tensorrt": "TensorRT", "tflite": "TensorFlow Lite", "coreml": "Core ML", "mediapipe": "MediaPipe",
    "rasa": "Rasa", "dialogflow": "Dialogflow", "bot framework": "Microsoft Bot Framework",
    # Additional Big Data & Data Engineering
    "presto": "Presto", "trino": "Trino", "athena": "Amazon Athena", "glue": "AWS Glue", "emr": "Amazon EMR", "kinesis": "Amazon Kinesis",
    "bigtable": "Google Cloud Bigtable", "dataflow": "Google Cloud Dataflow", "pub/sub": "Google Cloud Pub/Sub",
    "event hub": "Azure Event Hubs", "data factory": "Azure Data Factory", "blob storage": "Azure Blob Storage",
    "parquet": "Apache Parquet", "avro": "Apache Avro", "orc": "Apache ORC", "iceberg": "Apache Iceberg", "hudi": "Apache Hudi", "delta lake": "Delta Lake",
    "metastore": "Hive Metastore", "zookeeper": "Apache ZooKeeper", "superset": "Apache Superset",
    # Additional QA & Tester Specifics
    "manual testing": "Manual Testing", "black box testing": "Black Box Testing", "white box testing": "White Box Testing", "gray box testing": "Gray Box Testing", "sanity testing": "Sanity Testing", "exploratory testing": "Exploratory Testing", "adhoc testing": "Ad-hoc Testing",
    "performance testing": "Performance Testing", "load testing": "Load Testing", "stress testing": "Stress Testing", "soak testing": "Soak Testing", "spike testing": "Spike Testing",
    "security testing": "Security Testing", "penetration testing": "Penetration Testing", "accessibility testing": "Accessibility Testing", "usability testing": "Usability Testing", "localization testing": "Localization Testing",
    "api testing": "API Testing", "mobile testing": "Mobile Testing", "ui testing": "UI Testing", "database testing": "Database Testing",
    "appium": "Appium", "detox": "Detox", "espresso": "Espresso", "xcuitest": "XCUITest",
    "karate": "Karate DSL", "gatling": "Gatling", "blazemeter": "BlazeMeter", "artillery": "Artillery",
    "allure": "Allure Report", "reportportal": "ReportPortal", "testng": "TestNG", "junit": "JUnit",
    # Computer Engineering, Hardware & Robotics
    "vhdl": "VHDL", "verilog": "Verilog", "system verilog": "SystemVerilog", "digital logic": "Digital Logic", "fpga design": "FPGA Design", "asic design": "ASIC Design", "soc": "SoC",
    "arm cortex": "ARM Cortex", "avr": "AVR", "pic": "PIC", "8051": "8051", "msp430": "MSP430", "stm32": "STM32", "esp8266": "ESP8266", "esp32": "ESP32",
    "i2c": "I2C", "spi": "SPI", "uart": "UART", "can bus": "CAN Bus", "ethercat": "EtherCAT", "modbus": "Modbus", "usb": "USB", "pcie": "PCIe",
    "v-model": "V-Model", "autosar": "AUTOSAR", "misra": "MISRA C", "iso 26262": "ISO 26262", "iec 61508": "IEC 61508",
    "opencl": "OpenCL", "cuda": "CUDA", "vulkan": "Vulkan", "opengl": "OpenGL", "directx": "DirectX",
    "firmware": "Firmware", "bootloader": "Bootloader", "device drivers": "Device Drivers", "kernel development": "Kernel Development",
    # Additional Business & Management
    "project management": "Project Management", "product management": "Product Management", "program management": "Program Management", "scrum master": "Scrum Master", "product owner": "Product Owner",
    "pmp": "PMP", "prince2": "PRINCE2", "itil": "ITIL", "six sigma": "Six Sigma", "lean startup": "Lean Startup",
    "crm": "CRM", "erp": "ERP", "sap": "SAP", "salesforce": "Salesforce", "hubspot": "HubSpot", "dynamics 365": "Microsoft Dynamics",
    "bi": "Business Intelligence", "data visualization": "Data Visualization", "dashboarding": "Dashboarding", "reporting": "Reporting",
    # Soft Skills & Competencies
    "communication": "Communication", "leadership": "Leadership", "teamwork": "Teamwork", "collaboration": "Collaboration", "problem solving": "Problem Solving", "critical thinking": "Critical Thinking", "time management": "Time Management", "emotional intelligence": "Emotional Intelligence", "public speaking": "Public Speaking", "mentoring": "Mentoring", "coaching": "Coaching", "negotiation": "Negotiation", "conflict resolution": "Conflict Resolution", "adaptability": "Adaptability", "creativity": "Creativity",
    # Networking & Cybersecurity
    "networking": "Networking", "tcp/ip": "TCP/IP", "dns": "DNS", "dhcp": "DHCP", "snmp": "SNMP", "bgp": "BGP", "ospf": "OSPF", "sdn": "SDN", "nfv": "NFV",
    "wireshark": "Wireshark", "nmap": "Nmap", "metasploit": "Metasploit", "burp suite": "Burp Suite", "nessus": "Nessus", "snort": "Snort", "wireshark": "Wireshark",
    "cryptography": "Cryptography", "encryption": "Encryption", "ssl": "SSL/TLS", "tls": "SSL/TLS", "pki": "PKI", "ipsec": "IPsec", "ssh": "SSH",
    "siem": "SIEM", "soc": "SOC", "incident response": "Incident Response", "forensics": "Forensics", "malware analysis": "Malware Analysis", "threat hunting": "Threat Hunting",
    "cloud security": "Cloud Security", "devsecops": "DevSecOps", "iam": "IAM", "zero trust": "Zero Trust", "casb": "CASB", "dlp": "DLP",
    "compliance": "Compliance", "iso 27001": "ISO 27001", "pci dss": "PCI DSS", "soc2": "SOC2", "hipaa": "HIPAA", "gdpr": "GDPR", "nist": "NIST",
    # Mobile Development
    "swiftui": "SwiftUI", "uikit": "UIKit", "cocoa touch": "Cocoa Touch", "combine": "Combine Framework", "core data": "Core Data",
    "kotlin multiplatform": "Kotlin Multiplatform", "kmp": "Kotlin Multiplatform", "jetpack compose": "Jetpack Compose", "android sdk": "Android SDK", "android studio": "Android Studio",
    "react-native": "React Native", "expo": "Expo", "flutter": "Flutter", "dart": "Dart", "xamarin": "Xamarin", "ionic": "Ionic", "cordova": "Cordova",
    # Advanced Data Engineering & Analytics
    "data lake": "Data Lake", "data warehouse": "Data Warehouse", "data mart": "Data Mart", "etl": "ETL", "elt": "ELT", "data pipeline": "Data Pipeline",
    "redshift": "Amazon Redshift", "snowflake": "Snowflake", "bigquery": "Google BigQuery", "synapse": "Azure Synapse", "clickhouse": "ClickHouse", "vertica": "Vertica",
    "glue": "AWS Glue", "athena": "Amazon Athena", "step functions": "AWS Step Functions",
    "dbt": "dbt", "fivetran": "Fivetran", "stitch": "Stitch", "matillion": "Matillion", "airbyte": "Airbyte",
    "power query": "Power Query", "dax": "DAX", "m language": "M", "analysis services": "SSAS", "reporting services": "SSRS", "integration services": "SSIS",
    # More QA & SDET
    "sdet": "SDET", "test planning": "Test Planning", "test strategy": "Test Strategy", "defect tracking": "Defect Tracking", "bug tracking": "Bug Tracking", "jira service desk": "Jira",
    "loadrunner": "LoadRunner", "neoload": "NeoLoad", "soasta": "SOASTA", "silkperformer": "Silk Performer",
    "soapui": "SoapUI", "readyapi": "ReadyAPI", "rest-assured": "REST Assured", "pact": "Pact", "karate": "Karate DSL",
    "selenium grid": "Selenium Grid", "selenoid": "Selenoid", "zalenium": "Zalenium",
    "saucelabs": "Sauce Labs", "browserstack": "BrowserStack", "lambdatest": "LambdaTest",
    # More Software Engineering & Architecture
    "design patterns": "Design Patterns", "solid": "SOLID", "dry": "DRY", "kiss": "KISS", "yagni": "YAGNI",
    "monolithic architecture": "Monolith", "microservices": "Microservices", "serverless": "Serverless", "event-driven": "Event-Driven", "domain-driven design": "DDD",
    "cqrs": "CQRS", "event sourcing": "Event Sourcing", "message queues": "Message Queues", "pub/sub": "Pub/Sub",
    "api gateway": "API Gateway", "service mesh": "Service Mesh", "load balancing": "Load Balancing", "caching": "Caching",
    "concurrency": "Concurrency", "parallelism": "Parallelism", "multithreading": "Multithreading", "asynchronous programming": "Async",
    # More IT & Support
    "it support": "IT Support", "helpdesk": "Helpdesk", "desktop support": "Desktop Support", "technical support": "Technical Support",
    "active directory": "Active Directory", "ad": "Active Directory", "ldap": "LDAP", "group policy": "Group Policy",
    "virtualization": "Virtualization", "vmware": "VMware", "hyper-v": "Hyper-V", "kvm": "KVM", "proxmox": "Proxmox", "virtualbox": "VirtualBox",
    "storage": "Storage", "san": "SAN", "nas": "NAS", "iscsi": "iSCSI", "nfs": "NFS",
    "backup": "Backup", "disaster recovery": "Disaster Recovery", "veeam": "Veeam", "commvault": "Commvault", "veritas": "Veritas",
}





def skill_normalization(raw_skills: List[str]) -> List[str]:
    """Normalize skill names to a canonical taxonomy.

    Deduplicates and maps variant names (e.g. 'python3' -> 'Python').
    Unknown skills are title-cased and kept as-is.
    """
    seen = set()
    normalized = []
    for skill in raw_skills:
        key = skill.strip().lower()
        if not key:
            continue
        canonical = SKILL_TAXONOMY.get(key, skill.strip().title())
        if canonical.lower() not in seen:
            seen.add(canonical.lower())
            normalized.append(canonical)
    return normalized


# ---------------------------------------------------------------------------
# OpenAI API helper  (uses JSON mode for guaranteed valid output)
# ---------------------------------------------------------------------------
def _call_openai_json(system_prompt: str, user_prompt: str, max_retries: int = 3) -> dict:
    """Call OpenAI with JSON response_format for guaranteed valid JSON.
    
    Includes exponential backoff with jitter for rate limit resilience.
    """
    client = _get_client()
    for attempt in range(max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = response.choices[0].message.content.strip()
            return json.loads(text)
        except json.JSONDecodeError:
            if attempt < max_retries:
                time.sleep(1)
                continue
            return {}
        except Exception as e:
            error_str = str(e).lower()
            if attempt < max_retries:
                # Exponential backoff with jitter for rate limits
                if "rate_limit" in error_str or "429" in error_str:
                    wait_time = (2 ** attempt) + (time.time() % 1)  # jitter
                    print(f"  [RATE LIMIT] Retry {attempt + 1}/{max_retries} in {wait_time:.1f}s")
                    time.sleep(wait_time)
                else:
                    time.sleep(2 ** attempt)
                continue
            print(f"  [WARN] OpenAI API error after {max_retries + 1} attempts: {e}")
            return {}


# ---------------------------------------------------------------------------
# CandidateProfile Extraction
# ---------------------------------------------------------------------------
_CANDIDATE_SYSTEM = (
    "You are an expert HR data extraction engine. "
    "Your ONLY job is to extract structured data from CV/resume text "
    "and return valid JSON. Never add commentary outside JSON."
)

_CANDIDATE_USER = """Analyze the following CV text and extract a structured candidate profile.

## CV TEXT:
{cv_text}

## CANDIDATE FILE NAME:
{candidate_name}

{jd_section}

## EXTRACTION RULES:
1. **years_of_experience**: {exp_rule}
2. **technical_skills**: All programming languages, frameworks, tools, platforms, databases mentioned.
3. **soft_skills**: Leadership, communication, teamwork, problem-solving, etc.
4. **education**: Each degree with field and institution. Use "Unknown" for missing fields.
5. **certifications**: Professional certifications only (AWS, PMP, etc.). Empty list if none.
6. **companies**: Previous employers. Empty list if none mentioned.
7. **job_titles**: All professional titles held. Empty list if none.
8. **employment_gaps_months**: Estimated total gap months between jobs. 0 if continuous or unknown.
9. **locations**: Cities, countries, or "Remote" mentioned.

## OUTPUT FORMAT (strict JSON):
{{
  "name": "{candidate_name}",
  "years_of_experience": <float>,
  "technical_skills": ["skill1", "skill2"],
  "soft_skills": ["skill1", "skill2"],
  "education": [
    {{"degree": "BS/MS/PhD/Diploma/...", "field": "field of study", "institution": "university name"}}
  ],
  "certifications": ["cert1"],
  "companies": ["company1"],
  "job_titles": ["title1"],
  "employment_gaps_months": <int>,
  "locations": ["location1"]
}}

Return ONLY the JSON object. No other text."""


def _default_candidate_profile(candidate_name: str) -> Dict:
    return {
        "name": candidate_name,
        "years_of_experience": 0,
        "technical_skills": [],
        "soft_skills": [],
        "education": [],
        "certifications": [],
        "companies": [],
        "job_titles": [],
        "employment_gaps_months": 0,
        "locations": [],
    }


def extract_candidate_profile(cv_text: str, candidate_name: str, jd_text: str = "") -> Dict:
    """Extract a structured CandidateProfile from CV text using OpenAI.

    Returns cached result when available. On failure returns a minimal
    valid profile dict.
    """
    # Use jd_text hash in cache key to ensure we recalculate if JD changes
    cache_text = cv_text + (jd_text if jd_text else "")
    cached = get_cached("cp", cache_text)
    if cached is not None:
        print(f"  [CACHE HIT] {candidate_name}")
        return cached

    print(f"  -> Extracting profile for {candidate_name}...")
    
    jd_section = f"## JOB DESCRIPTION:\n{jd_text[:2000]}\n" if jd_text else ""
    exp_rule = (
        "Calculate years of professional experience specifically relevant to the Job Description. "
        "Do not include unrelated general experience."
        if jd_text else
        "Calculate total professional years. If only graduation year is available, estimate from that. Use 0 if unclear."
    )
    
    prompt = _CANDIDATE_USER.format(
        cv_text=cv_text[:8000], 
        candidate_name=candidate_name,
        jd_section=jd_section,
        exp_rule=exp_rule
    )
    result = _call_openai_json(_CANDIDATE_SYSTEM, prompt)

    if not result:
        print(f"  [WARN] Extraction failed for {candidate_name}, using defaults")
        result = _default_candidate_profile(candidate_name)
    else:
        result.setdefault("name", candidate_name)
        # Normalize extracted skills
        result["technical_skills"] = skill_normalization(
            result.get("technical_skills", [])
        )
        result["soft_skills"] = skill_normalization(
            result.get("soft_skills", [])
        )
        # Ensure all expected keys exist
        for key, default in _default_candidate_profile(candidate_name).items():
            result.setdefault(key, default)

    set_cached("cp", cv_text, result)
    return result


# ---------------------------------------------------------------------------
# JDProfile Parsing & Dynamic Weights
# ---------------------------------------------------------------------------
_JD_SYSTEM = (
    "You are an expert job description analyst. "
    "Extract structured requirements from JD text and return valid JSON only."
)

_JD_USER = """Analyze the following Job Description and extract structured requirements.

## JOB DESCRIPTION:
{jd_text}

## EXTRACTION RULES:
1. **must_have_skills**: Skills explicitly required or listed under "Required".
2. **nice_to_have_skills**: Skills listed as "preferred", "bonus", "nice to have".
3. **min_years_experience**: Minimum years stated. 0 if not mentioned.
4. **ideal_years_experience**: Upper range or ideal years. Same as min if no range.
5. **preferred_education**: Education requirement as stated.
6. **emphasis_type**: Determine the role emphasis:
   - "technical" = role focuses primarily on coding, architecture, system design
   - "leadership" = role focuses on management, team leading, strategy
   - "balanced" = equal mix of technical and leadership/soft skills
7. **required_certifications**: Explicitly required certs. Empty list if none.

## OUTPUT FORMAT (strict JSON):
{{
  "must_have_skills": ["skill1", "skill2"],
  "nice_to_have_skills": ["skill1", "skill2"],
  "min_years_experience": <int>,
  "ideal_years_experience": <int>,
  "preferred_education": "degree description",
  "emphasis_type": "technical|leadership|balanced",
  "required_certifications": ["cert1"]
}}

Return ONLY the JSON object. No other text."""


def _default_jd_profile() -> Dict:
    return {
        "must_have_skills": [],
        "nice_to_have_skills": [],
        "min_years_experience": 0,
        "ideal_years_experience": 0,
        "preferred_education": "Not specified",
        "emphasis_type": "balanced",
        "required_certifications": [],
        "dynamic_weights": calculate_dynamic_weights("balanced"),
    }


def calculate_dynamic_weights(emphasis_type: str) -> Dict[str, float]:
    """Return scoring weights dynamically adjusted based on job emphasis.

    Weight profiles shift by ~+/-15% relative to a balanced baseline:
      - balanced:   skills=0.30  experience=0.25  education=0.15  soft_skills=0.15  growth=0.15
      - technical:  skills=0.40  experience=0.25  education=0.15  soft_skills=0.10  growth=0.10
      - leadership: skills=0.20  experience=0.25  education=0.10  soft_skills=0.25  growth=0.20
    """
    profiles = {
        "technical": {
            "skills": 0.40,
            "experience": 0.25,
            "education": 0.15,
            "soft_skills": 0.10,
            "growth": 0.10,
        },
        "leadership": {
            "skills": 0.20,
            "experience": 0.25,
            "education": 0.10,
            "soft_skills": 0.25,
            "growth": 0.20,
        },
        "balanced": {
            "skills": 0.30,
            "experience": 0.25,
            "education": 0.15,
            "soft_skills": 0.15,
            "growth": 0.15,
        },
    }
    return profiles.get(emphasis_type.lower().strip(), profiles["balanced"])


def parse_jd_profile(jd_text: str) -> Dict:
    """Parse JD text into a JDProfile with dynamic scoring weights.

    Returns cached result when available. On failure returns defaults.
    """
    cached = get_cached("jd", jd_text)
    if cached is not None:
        print("  [CACHE HIT] JD profile loaded from cache")
        return cached

    print("  -> Parsing JD with OpenAI...")
    prompt = _JD_USER.format(jd_text=jd_text[:6000])
    result = _call_openai_json(_JD_SYSTEM, prompt)

    if not result:
        print("  [WARN] JD parsing failed, using defaults")
        result = _default_jd_profile()
    else:
        # Normalize extracted skills
        result["must_have_skills"] = skill_normalization(
            result.get("must_have_skills", [])
        )
        result["nice_to_have_skills"] = skill_normalization(
            result.get("nice_to_have_skills", [])
        )
        # Ensure all keys
        for key, default in _default_jd_profile().items():
            result.setdefault(key, default)
        # Calculate and attach dynamic weights
        emphasis = result.get("emphasis_type", "balanced")
        result["dynamic_weights"] = calculate_dynamic_weights(emphasis)

    set_cached("jd", jd_text, result)
    return result


# ---------------------------------------------------------------------------
# Convenience: batch extraction for a list of loaded docs
# ---------------------------------------------------------------------------
def extract_profiles_batch(docs: list, jd_text: str = "", progress_callback=None) -> Dict[str, Dict]:
    """Extract CandidateProfiles for all unique candidates in a doc list.

    Uses ThreadPoolExecutor for concurrent extraction. Cache hits are
    returned instantly; only uncached profiles require API calls.

    Args:
        docs: LangChain Document objects with metadata['candidate_name'].
        jd_text: Optional job description text for relevance-based extraction.
        progress_callback: Optional callback(stage, current, total, message).

    Returns:
        Dict mapping candidate_name -> CandidateProfile.
    """
    profiles: Dict[str, Dict] = {}
    # Group pages by candidate
    candidate_texts: Dict[str, str] = {}
    for doc in docs:
        name = doc.metadata.get("candidate_name", "Unknown")
        candidate_texts.setdefault(name, "")
        candidate_texts[name] += doc.page_content + "\n"

    total = len(candidate_texts)
    print(f"\n[EXTRACT] Extracting structured profiles for {total} candidates...")
    
    if progress_callback:
        progress_callback("extracting", 0, total, f"Extracting {total} profiles...")
    
    # Worker function
    def extract_one(name_text_pair):
        name, full_text = name_text_pair
        return name, extract_candidate_profile(full_text, name, jd_text)
    
    # Use concurrent extraction (max 5 workers to respect rate limits)
    max_workers = min(5, total) if total > 0 else 1
    completed = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(extract_one, item): item[0]
            for item in candidate_texts.items()
        }
        for future in as_completed(futures):
            name, profile = future.result()
            profiles[name] = profile
            completed += 1
            
            if progress_callback:
                progress_callback("extracting", completed, total,
                                  f"{completed}/{total} profiles extracted")
            if completed % 10 == 0 or completed == total:
                print(f"  [EXTRACT] {completed}/{total} profiles extracted")

    return profiles


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Quick sanity checks (no API calls)
    print("=== Skill Normalization Test ===")
    raw = ["python3", "Python", "js", "reactjs", "AWS", "amazon web services", "k8s", "NoSQL"]
    print(f"  Input:  {raw}")
    print(f"  Output: {skill_normalization(raw)}")

    print("\n=== Dynamic Weights Test ===")
    for emphasis in ["technical", "leadership", "balanced"]:
        w = calculate_dynamic_weights(emphasis)
        total = sum(w.values())
        print(f"  {emphasis:12s}: {w}  (sum={total:.2f})")

    print("\n[OK] Module loaded successfully. Use extract_candidate_profile() and parse_jd_profile() with API key.")
