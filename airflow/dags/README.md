# DAGs NovaShop

Ce répertoire recevra le DAG `novashop_pipeline.py` au Jour 3. Le DAG orchestrera le chargement OLTP, les snapshots, le build et les tests dbt, puis la publication des métriques.

Les secrets ne doivent jamais être écrits dans un DAG. Ils seront injectés par variables d'environnement ou connexions Airflow locales ignorées par Git.
