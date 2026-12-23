-- ============================================================================
-- Oracle SQL Standalone Sample Load: 20 Benchmark Patients (P9001..P9020)
-- Useful for Oracle Live SQL / SQL Developer quick validation without SQL*Loader.
-- Run AFTER 01_ddl_star_schema.sql and 02_load_data.sql.
-- ============================================================================

INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9001', '50-64', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9002', '65-79', 'Female', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9003', '35-49', 'Female', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9004', '18-34', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9005', '0-17',  'Female', 'Medicaid');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9006', '35-49', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9007', '65-79', 'Male', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9008', '80+',   'Female', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9010', '50-64', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9011', '65-79', 'Female', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9012', '35-49', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9013', '50-64', 'Female', 'Medicaid');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9014', '18-34', 'Female', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9016', '80+',   'Male', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9017', '35-49', 'Female', 'Self-Pay');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9018', '50-64', 'Male', 'Commercial');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9019', '65-79', 'Female', 'Medicare');
INSERT INTO DIM_PATIENT (patient_id, age_group, gender, insurance_type) VALUES ('P9020', '18-34', 'Other', 'Commercial');

-- Cleaned Fact Rows for Benchmark Patients (18 valid patients = 20 cleaned rows; P9009 & P9015 quarantined)
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9001','P9001','DEPT_CARD',20250105,20250108,TIMESTAMP '2025-01-05 08:00:00',TIMESTAMP '2025-01-08 14:00:00','Emergency','DISCHARGED','Home','Acute Coronary Syndrome','CARD-B04',1,0,0,0,NULL,78.00,3.2500,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9002','P9002','DEPT_GENM',20250210,20250215,TIMESTAMP '2025-02-10 10:30:00',TIMESTAMP '2025-02-15 10:30:00','Urgent','DISCHARGED','Home','Pneumonia','GENM-B12',1,0,0,0,NULL,120.00,5.0000,5,5);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9003','P9003','DEPT_ORTH',20250227,20250302,TIMESTAMP '2025-02-27 18:00:00',TIMESTAMP '2025-03-02 06:00:00','Elective','DISCHARGED','Rehab','Knee Replacement','ORTH-B07',1,0,0,0,NULL,60.00,2.5000,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9004','P9004','DEPT_EMER',20250314,20250314,TIMESTAMP '2025-03-14 08:00:00',TIMESTAMP '2025-03-14 14:00:00','Emergency','DISCHARGED','Home','Chest Pain Rule-Out','EMER-B02',1,0,1,0,NULL,6.00,0.2500,0,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9005','P9005','DEPT_PEDS',20250403,20250403,TIMESTAMP '2025-04-03 07:30:00',TIMESTAMP '2025-04-03 18:45:00','Emergency','DISCHARGED','Home','Dehydration','PEDS-B05',1,0,1,0,NULL,11.25,0.4688,0,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9006','P9006','DEPT_CARD',20250519,20250519,TIMESTAMP '2025-05-19 09:00:00',TIMESTAMP '2025-05-19 12:00:00','Elective','DISCHARGED','Home','Cath Lab Observation','CARD-B11',1,0,1,0,NULL,3.00,0.1250,0,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9007','P9007','DEPT_ICU',20251228,NULL,TIMESTAMP '2025-12-28 11:00:00',NULL,'Emergency','ACTIVE','Ongoing','Respiratory Failure','ICU-B03',0,1,0,0,NULL,NULL,NULL,NULL,NULL);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9008','P9008','DEPT_GENM',20251230,NULL,TIMESTAMP '2025-12-30 22:00:00',NULL,'Urgent','ACTIVE','Ongoing','COPD Exacerbation','GENM-B19',0,1,0,0,NULL,NULL,NULL,NULL,NULL);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9010','P9010','DEPT_EMER',20250710,20250711,TIMESTAMP '2025-07-10 08:00:00',TIMESTAMP '2025-07-11 20:00:00','Emergency','DISCHARGED','Transfer','Chest Pain Rule-Out','EMER-B05',1,0,0,1,'Transfer overlap resolved: end capped from 2025-07-12 14:00 to 2025-07-11 20:00',36.00,1.5000,1,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9011','P9010','DEPT_ICU',20250711,20250715,TIMESTAMP '2025-07-11 20:00:00',TIMESTAMP '2025-07-15 20:00:00','Transfer','DISCHARGED','Home','Sepsis','ICU-B09',1,0,0,1,'Transfer overlap target: prior stay ADM9010 capped',96.00,4.0000,4,4);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9012','P9011','DEPT_CARD',20250805,20250809,TIMESTAMP '2025-08-05 10:00:00',TIMESTAMP '2025-08-09 10:00:00','Urgent','DISCHARGED','Home','Heart Failure','CARD-B14',1,0,0,1,'Primary stay retained; overlapping duplicate ADM9013 quarantined',96.00,4.0000,4,4);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9014','P9012','DEPT_ORTH',20250918,20250921,TIMESTAMP '2025-09-18 14:00:00',TIMESTAMP '2025-09-21 08:00:00','Elective','DISCHARGED','Home','Spinal Fusion','ORTH-B03',1,0,0,0,NULL,66.00,2.7500,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9015','P9013','DEPT_CARD',20251025,20251028,TIMESTAMP '2025-10-25 06:00:00',TIMESTAMP '2025-10-28 12:00:00','Urgent','DISCHARGED','Home','Arrhythmia','CARD-B06',1,0,0,0,NULL,78.00,3.2500,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9016','P9014','DEPT_PEDS',20250501,20250504,TIMESTAMP '2025-05-01 12:00:00',TIMESTAMP '2025-05-04 00:00:00','Emergency','DISCHARGED','Home','Asthma Exacerbation','PEDS-B01',1,0,0,0,NULL,60.00,2.5000,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9018','P9016','DEPT_ICU',20251025,20251108,TIMESTAMP '2025-10-25 09:00:00',TIMESTAMP '2025-11-08 09:00:00','Emergency','DISCHARGED','Rehab','Sepsis','ICU-B15',1,0,0,0,NULL,336.00,14.0000,14,14);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9019','P9017','DEPT_EMER',20250420,20250421,TIMESTAMP '2025-04-20 22:00:00',TIMESTAMP '2025-04-21 10:00:00','Emergency','DISCHARGED','Home','Syncope','EMER-B08',1,0,0,0,NULL,12.00,0.5000,1,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9020','P9018','DEPT_EMER',20250602,20250602,TIMESTAMP '2025-06-02 08:00:00',TIMESTAMP '2025-06-02 12:00:00','Emergency','DISCHARGED','Home','Abdominal Pain','EMER-B03',1,0,1,0,NULL,4.00,0.1667,0,1);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9021','P9018','DEPT_GENM',20250602,20250605,TIMESTAMP '2025-06-02 18:00:00',TIMESTAMP '2025-06-05 18:00:00','Emergency','DISCHARGED','Home','UTI / Pyelonephritis','GENM-B22',1,0,0,0,NULL,72.00,3.0000,3,3);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9022','P9019','DEPT_GENM',20251224,20251229,TIMESTAMP '2025-12-24 15:00:00',TIMESTAMP '2025-12-29 09:00:00','Urgent','DISCHARGED','Home','Pneumonia','GENM-B30',1,0,0,0,NULL,114.00,4.7500,5,5);
INSERT INTO FACT_ADMISSIONS VALUES ('ADM9023','P9020','DEPT_EMER',20251231,20251231,TIMESTAMP '2025-12-31 07:00:00',TIMESTAMP '2025-12-31 19:00:00','Emergency','DISCHARGED','Home','Mild Trauma','EMER-B10',1,0,1,0,NULL,12.00,0.5000,0,1);

COMMIT;
