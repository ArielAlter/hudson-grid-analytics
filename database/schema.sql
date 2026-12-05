PRAGMA foreign_keys=ON;
CREATE TABLE geographic_regions(fips TEXT PRIMARY KEY, county TEXT UNIQUE NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL);
CREATE TABLE weather_observations(fips TEXT REFERENCES geographic_regions NOT NULL,date TEXT NOT NULL,temp_c REAL,wind_kmh REAL,gust_kmh REAL,rain_mm REAL,snow_cm REAL,PRIMARY KEY(fips,date));
CREATE TABLE outage_days(fips TEXT REFERENCES geographic_regions NOT NULL,date TEXT NOT NULL,peak INTEGER NOT NULL CHECK(peak>=0), samples INTEGER NOT NULL CHECK(samples>0),PRIMARY KEY(fips,date));
CREATE TABLE risk_predictions(fips TEXT REFERENCES geographic_regions NOT NULL,date TEXT NOT NULL,probability REAL NOT NULL CHECK(probability BETWEEN 0 AND 1),PRIMARY KEY(fips,date));
CREATE TABLE maintenance_priorities(fips TEXT,date TEXT,score REAL NOT NULL,frequency REAL NOT NULL,mean_peak REAL NOT NULL,impact_rank REAL NOT NULL,action TEXT NOT NULL,PRIMARY KEY(fips,date),FOREIGN KEY(fips,date) REFERENCES risk_predictions);
CREATE TABLE model_performance(model TEXT PRIMARY KEY, threshold REAL,cv_ap REAL,accuracy REAL,precision REAL,recall REAL,f1 REAL,roc_auc REAL,average_precision REAL,pr_auc REAL,brier REAL);
CREATE INDEX risk_date ON risk_predictions(date);
CREATE INDEX outage_date ON outage_days(date);

CREATE TABLE storm_events(event_id INTEGER PRIMARY KEY, fips TEXT NOT NULL REFERENCES geographic_regions, date TEXT NOT NULL, event_type TEXT NOT NULL);
CREATE INDEX storm_date ON storm_events(fips,date);
