{
  runCommand,
  python3,
  src,
  exportedState,
}:
runCommand "coolerctl-matches-the-api-document"
  {
    nativeBuildInputs = [
      (python3.withPackages (p: [
        p.click
        p.jsonschema
        p.pytest
        p.requests
      ]))
    ];
    COOLERCONTROL_OPENAPI = "${src}/openapi/openapi.json";
    COOLERCONTROL_EXPORTED_STATE = exportedState;
  }
  ''
    cp -r ${../coolerctl} coolerctl
    PYTHONPATH=$PWD pytest -p no:cacheprovider coolerctl/test_api_document.py
    touch "$out"
  ''
