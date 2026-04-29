# GDIS Hub Daily Release Automation
Le but de ce projet est d'automatiser la recherche et notification au CSGDI de la diffusion des données de Statistiques Canada qui sont reliées au genre, la diversité et l'inclusion.

## **Description du stage:**
Le Carrefour des statistiques sur le genre, la diversité et l’inclusion (CSGDI) regroupe toutes les données de Statistique Canada (SC) qui lui sont reliés. SC diffuse des données régulièrement, et présentement l’ajout des données connexes au CSGDI se fait manuellement, cependant ce travail est en conflit avec d’autres priorités retardant la mise à jour du CSGDI. L’objectif de ce stage sera d’aider avec l’élaboration d’un processus automatisé qui : 
1. Fera l’extraction web des données diffusées par SC quotidiennement,
2. Identifiera les données qui sont reliées au genre, la diversité, et à l’inclusion utilisant des mots clés. 
3. Classifiera les diffusions reliées au CSGDI dans un document Excel, avec les mots clés identifiés, 
4. Enverra des notifications aux clients du CSGDI une fois que le travail est complet. Ce projet nécessitera probablement l’utilisation de grands modèles de langues à travers une plateforme web SC pour Python ou R.

## Utilisation

### Extraction de données web



### **Temporary Files**
Temporatry file to handle crach in **CACHED** folder
- scraped_doc.json: scraped doc from scheduled link
- scraped_infographic_data.json : scraped doc from infographic link
- llm_answer.json: analyse LLM of doc from sctraped_doc.json
- llm_answer_infographic.json: analyse LLM of doc from scraped_infographic_data.json



### Courriel
Services partagé Canada (SSC) a créé le service 'CERES-Cloud Email Relay' qui permet à STATCAN d'envoyer des courriels non-classifiés utilisant un relais SMTP.

#### Environment de SMTP (temporaire)
Des variables environmental (.env) dans répertoire racine.

```
SMTP_USER=(your key here)
SMTP_PASSWORD=(your key here)
```

La production doit utiliser 'Gitlab Secrets Manager': https://docs.gitlab.com/ci/secrets/secrets_manager/.

## **Documentation et liens externes**
- Diagramme de flux du processus: https://confluenceb.statcan.ca/spaces/OIDRPAARP/pages/1139043762/CGDIS+High-Level+Current-State+Diagram
- GDIS: https://www.statcan.gc.ca/hub-carrefour/gdis-sgdi/index-eng.htm
- The Zone: https://zone.pages.cloud.statcan.ca/docs/en/index.html

