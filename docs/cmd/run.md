
# How run
1. python -m flask --app run:app run --host=192.168.1.23 --port=5000


# wifi office at chalatex 2004
2../.venv_Diagnosis_rice_disease/Scripts/python.exe -m flask --app run:app run --host=192.168.1.19 --port=5000

IP Wifi For company 2004: 192.168.1.23

Install project dependencies into the same Python interpreter used to run Flask:

python -m pip install -r requirements.txt
python -m pip show onnxruntime
python -m flask --app run:app run --host=192.168.1.23 --port=5000
python -m flask --app run:app run --host=192.168.1.16 --port=5000

To use a dedicated virtual environment ong Windows:

py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip show onnxruntime
.venv\Scripts\python -m flask --app run:app run --host=192.168.1.23 --port=5000