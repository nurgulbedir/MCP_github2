"""
Command Line Interface
Terminal'den kullanım için CLI arayüzü
"""

import argparse
import json
import sys
import re  # <-- RegEx için ekledik
from typing import Dict, Any, Optional
from datetime import datetime

# Local modüller
from creator.api_parser import OpenAPIParser
from creator.api_client import APIClient
from auth_handler import AuthHandler
from utils import Logger, ParameterValidator, ResponseFormatter


class CLITool:
    """Command line interface for the Swagger API tool"""

    def __init__(self):
        self.logger = Logger()
        self.parser = OpenAPIParser()
        self.client = None
        self.auth_handler = AuthHandler()  # AuthHandler'a burada ihtiyacımız olmayabilir, client'a entegre edilebilir

    def run(self):
        """CLI uygulamasını çalıştır"""
        args = self._parse_arguments()

        try:
            if args.command == 'load':
                self._load_spec_command(args)
            elif args.command == 'list':
                self._list_endpoints_command(args)
            elif args.command == 'call':
                self._call_endpoint_command(args)
            elif args.command == 'generate':
                self._generate_functions_command(args)
            else:
                print("Geçersiz komut. --help için yardım alın.")

        except Exception as e:
            self.logger.error(f"CLI error: {str(e)}")
            print(f"Hata: {str(e)}")
            sys.exit(1)

    def _parse_arguments(self):
        """Command line argümanlarını parse et"""
        parser = argparse.ArgumentParser(
            description="Swagger/OpenAPI Automatic API Tool CLI"
        )

        subparsers = parser.add_subparsers(dest='command', help='Available commands')

        # Load command
        load_parser = subparsers.add_parser('load', help='Load API specification')
        load_parser.add_argument('url', help='Swagger/OpenAPI JSON URL')
        load_parser.add_argument('--output', '-o', help='Output file for parsed spec')

        # List command
        list_parser = subparsers.add_parser('list', help='List all endpoints')
        list_parser.add_argument('spec_file', help='Parsed specification file')
        list_parser.add_argument('--format', choices=['table', 'json'], default='table')

        # Call command
        call_parser = subparsers.add_parser('call', help='Call an endpoint')
        call_parser.add_argument('spec_file', help='Parsed specification file')
        call_parser.add_argument('endpoint_id', help='Endpoint operation ID')
        call_parser.add_argument('--params', help='Parameters as JSON string')
        call_parser.add_argument('--auth-token', help='Bearer token')
        call_parser.add_argument('--api-key',
                                 help='API key (e.g., --api-key "header_name:api_value")')  # API Key formatı güncellendi

        # Generate command
        generate_parser = subparsers.add_parser('generate', help='Generate Python functions')
        generate_parser.add_argument('spec_file', help='Parsed specification file')
        generate_parser.add_argument('--output', '-o', default='generated_api.py', help='Output Python file')

        return parser.parse_args()

    def _load_spec_command(self, args):
        """Load specification command"""
        print(f"Loading API specification from: {args.url}")

        try:
            spec = self.parser.load_spec(args.url)
            if spec:
                endpoints = self.parser.parse_endpoints()

                # Save to file if requested
                if args.output:
                    output_data = {
                        'spec': spec,
                        'endpoints': endpoints,
                        'info': self.parser.info,
                        'base_url': self.parser.base_url,
                        'security_schemes': self.parser.security_schemes
                    }

                    with open(args.output, 'w') as f:
                        json.dump(output_data, f, indent=2)
                    print(f"Specification saved to: {args.output}")

                print(f"✅ Successfully loaded: {self.parser.info.get('title', 'Unknown API')}")
                print(f"📍 Base URL: {self.parser.base_url}")
                print(f"🔗 Endpoints: {len(endpoints)}")
            else:
                print("❌ Failed to load specification (no spec returned)")
                sys.exit(1)
        except Exception as e:
            print(f"❌ Failed to load specification: {str(e)}")
            sys.exit(1)

    def _list_endpoints_command(self, args):
        """List endpoints command"""
        try:
            with open(args.spec_file, 'r') as f:
                data = json.load(f)

            endpoints = data.get('endpoints', {})

            if args.format == 'json':
                print(json.dumps(endpoints, indent=2))
            else:
                # Table format
                print(f"\n📋 API Endpoints ({len(endpoints)} total):")
                print("-" * 80)
                print(f"{'Method':<8} {'Path':<30} {'Summary':<40}")
                print("-" * 80)

                for endpoint_id, endpoint in endpoints.items():
                    method = endpoint['method']
                    path = endpoint['path']
                    summary = endpoint.get('summary', '')
                    if len(summary) > 37:
                        summary = summary[:37] + '...'  # Özeti kısalt
                    print(f"{method:<8} {path:<30} {summary:<40}")
                print("-" * 80)

        except FileNotFoundError:
            print(f"❌ File not found: {args.spec_file}")
            sys.exit(1)
        except json.JSONDecodeError:
            print(f"❌ Invalid JSON file: {args.spec_file}")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Error listing endpoints: {str(e)}")
            sys.exit(1)

    def _call_endpoint_command(self, args):
        """Call endpoint command"""
        try:
            # Load specification
            with open(args.spec_file, 'r') as f:
                data = json.load(f)

            endpoints = data.get('endpoints', {})
            endpoint = endpoints.get(args.endpoint_id)

            if not endpoint:
                print(f"❌ Endpoint not found: {args.endpoint_id}")
                sys.exit(1)

            # Parse parameters
            params = {}
            if args.params:
                try:
                    params = json.loads(args.params)
                except json.JSONDecodeError:
                    print("❌ Invalid JSON in --params. Ensure it's a valid JSON string.")
                    sys.exit(1)

            # Setup authentication
            auth_config = {}
            if args.auth_token:
                auth_config = {
                    'type': 'bearer',
                    'scheme': {'type': 'http', 'scheme': 'bearer'},
                    'token': args.auth_token
                }
            elif args.api_key:
                # API key formatı: "header_name:api_value"
                if ':' not in args.api_key:
                    print("❌ Invalid API key format. Use 'header_name:api_value'.")
                    sys.exit(1)
                header_name, api_value = args.api_key.split(':', 1)
                auth_config = {
                    'type': 'apikey',
                    'scheme': {'type': 'apiKey', 'in': 'header', 'name': header_name.strip()},
                    'api_key': api_value.strip()
                }

            # Create client and execute
            # Base URL'in data içinde olduğundan emin olun
            base_url = data.get('base_url')
            if not base_url:
                raise ValueError("Base URL not found in the loaded specification.")

            self.client = APIClient(base_url, auth_config)

            print(f"🚀 Calling {endpoint['method']} {endpoint['path']}")

            # Parametreleri doğru kategoriye ayır
            path_params = {k: v for k, v in params.items() if k in endpoint.get('path_params', {})}
            query_params = {k: v for k, v in params.items() if k in endpoint.get('query_params', {})}
            request_body = {k: v for k, v in params.items() if k not in path_params and k not in query_params} \
                if endpoint.get('request_body') else None

            # `execute_request` metodu tek bir `params` dict'i bekliyor
            request_params = {
                'path_params': path_params,
                'query_params': query_params,
                'request_body': request_body
            }

            response_data = self.client.execute_request(endpoint, request_params)

            # Display response
            print(f"\n📤 Response:")
            print(ResponseFormatter.get_response_summary(response_data))

            if response_data.get('data'):
                print(f"\n📄 Response Body:")
                print(ResponseFormatter.format_json_response(response_data['data']))

        except FileNotFoundError:
            print(f"❌ File not found: {args.spec_file}")
            sys.exit(1)
        except json.JSONDecodeError:
            print(f"❌ Invalid JSON file: {args.spec_file}")
            sys.exit(1)
        except ValueError as ve:
            print(f"❌ Configuration error: {str(ve)}")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Error during API call: {str(e)}")
            sys.exit(1)

    def _generate_functions_command(self, args):
        """Generate Python functions command"""
        try:
            with open(args.spec_file, 'r') as f:
                data = json.load(f)

            endpoints = data.get('endpoints', {})

            code_lines = [
                '"""',
                f'Generated API functions for {data.get("info", {}).get("title", "API")}',
                f'Generated at: {datetime.now().isoformat()}',
                f'Base URL: {data.get("base_url", "")}',
                '"""',
                '',
                'import httpx',
                'import json',
                'import re',  # regex'e ihtiyaç duyabiliriz
                'from typing import Dict, Any, Optional',
                '',
                # APIClient ve AuthHandler'ı import et
                f'from creator.api_client import APIClient',
                f'from auth_handler import AuthHandler',
                f'from utils import Logger, ResponseFormatter',  # Logger ve ResponseFormatter da ekledik
                '',
                f'BASE_URL = "{data.get("base_url", "")}"',
                '',
                'class GeneratedAPI:',
                '    def __init__(self, base_url: str = BASE_URL, auth_config: Optional[Dict[str, Any]] = None):',
                '        self.logger = Logger()',  # Logger'ı burada oluştur
                '        self.client = APIClient(base_url, auth_config)',
                '        self.endpoints_meta = {',
            ]

            # Endpoint meta bilgilerini GeneratedAPI sınıfına dahil et
            for endpoint_id, endpoint in endpoints.items():
                clean_endpoint_id = re.sub(r'[^a-zA-Z0-9_]', '_', endpoint_id)
                # JSON çıktısını tek satırda tutmak için dumps'ı kullanıyoruz
                # ve sonra girintiyi ayarlıyoruz.
                endpoint_json_str = json.dumps(endpoint, indent=4)
                indented_endpoint_json_str = "\n".join(
                    ["            " + line for line in endpoint_json_str.split('\n')])

                code_lines.append(f"            '{clean_endpoint_id}': {indented_endpoint_json_str},")
            code_lines.append('        }')
            code_lines.append('')

            # Generate functions as methods of GeneratedAPI class
            for endpoint_id, endpoint in endpoints.items():
                function_code_template = self.parser._generate_function_code(endpoint)

                # Metodu GeneratedAPI sınıfının içine al
                indented_function_code = "\n".join(
                    ["    " + line for line in function_code_template.strip().split('\n')])

                # İçerideki placeholder'ı gerçek çağrı ile değiştir
                clean_endpoint_id = re.sub(r'[^a-zA-Z0-9_]', '_', endpoint_id)

                # _generate_function_code metodunda zaten print ve return satırları var.
                # Bu satırları gerçek API çağrısıyla değiştireceğiz.
                real_call_body = f'''
        # Fonksiyon parametrelerinden path ve query parametrelerini ayır
        _path_params = {{k: v for k, v in locals().items() if k in self.endpoints_meta['{clean_endpoint_id}']['path_params']}}
        _query_params = {{k: v for k, v in locals().items() if k in self.endpoints_meta['{clean_endpoint_id}']['query_params'] and v is not None}}
        _request_body = data # 'data' request body için ayrılmış parametre

        endpoint_details = self.endpoints_meta['{clean_endpoint_id}']

        request_params = {{
            'path_params': _path_params,
            'query_params': _query_params,
            'request_body': _request_body
        }}

        try:
            response_data = self.client.execute_request(endpoint_details, request_params)
            self.logger.info(f"Successfully called {{endpoint_details['method']}} {{endpoint_details['path']}}")
            return response_data
        except Exception as e:
            self.logger.error(f"Error calling {{endpoint_details['method']}} {{endpoint_details['path']}}: {{e}}")
            # Hata durumunda uygun bir yapı döndür
            return {{'status': 'error', 'message': str(e), 'data': None}}
'''
                # _generate_function_code metodunun varsayılan print/return satırını değiştiriyoruz
                # Metodun içinde tanımlanan varsayılan satırları hedeflemeliyiz
                # Önemli: _generate_function_code'un dönüş formatına göre bu satırı ayarlayın.
                # Örnekte varsayılan return satırı 'Function generated, actual call disabled.' içeriyordu.
                # Eğer _generate_function_code farklı bir başlangıç veriyorsa bu kısmı güncelleyin.
                # Şablon içinde print ve return satırlarını içeren bloku hedefliyoruz.

                # _generate_function_code'dan gelen şablonda bu kısım aşağıdaki gibiydi:
                # print(f"Calling endpoint: {endpoint.get('operationId', function_name)}")
                # ... diğer print satırları ...
                # return {'status': 'success', 'message': 'Function generated, actual call disabled.'}

                # Bu yüzden, bu placeholderları gerçek kodla değiştirmek için regex kullanmak daha güvenli olabilir
                # Veya _generate_function_code'u, bu kısmı boş bırakacak şekilde tasarlayabiliriz.
                # Geçici olarak, 'return {'status': 'success', 'message': 'Function generated, actual call disabled.'}' satırını arayıp değiştirelim.

                # Daha güvenli bir replacement için:
                # _generate_function_code metodunuzda pass yerine bu gerçek çağrı kodunu döndürmesini sağlamalısınız.
                # VEYA, cli.py içinde bu replacement'ı daha spesifik hale getirmelisiniz.
                # Şimdilik, _generate_function_code'daki 'pass' ifadesini hedefleyelim.

                # _generate_function_code metodu, sonunda 'pass' döndürecek şekilde güncellenmişti.
                # Bu durumda, 'pass' satırını gerçek çağrı kodumuzla değiştireceğiz.
                final_function_code = indented_function_code.replace("    pass", real_call_body.strip())

                code_lines.append(final_function_code)
                code_lines.append('')

            # Write to file
            with open(args.output, 'w') as f:
                f.write('\n'.join(code_lines))

            print(f"✅ Generated {len(endpoints)} functions in: {args.output}")

        except FileNotFoundError:
            print(f"❌ File not found: {args.spec_file}")
            sys.exit(1)
        except json.JSONDecodeError:
            print(f"❌ Invalid JSON file: {args.spec_file}")
            sys.exit(1)
        except Exception as e:
            print(f"❌ Error during function generation: {str(e)}")
            sys.exit(1)


def main():
    """CLI main function"""
    cli = CLITool()
    cli.run()


if __name__ == "__main__":
    main()