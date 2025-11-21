# Load libraries
library(haven)
library(tidyverse)

# Load data
df_clean <- read_csv("data/clean/warn_clean.csv")
df_companies <- read_csv("data/clean/warn_companies.csv")

kl_warn_ind <- read_dta("attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_ind_notices_appended.dta")

kl_warn_ind_alt <- read_csv("attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_ind_notices_appended.csv")

state_xwalk <- data.frame(
  state = state.name,
  state_abb = state.abb
)

# Clean K&L data
warn_ind <- kl_warn_ind %>% 
  select(warn_received_date = date_notice,
         start_effective_date = layoff_begin,
         number_of_workers = num_affected,
         state_abb = state) %>% 
  as.data.frame() %>% 
  left_join(state_xwalk) 

# Identify non-unique rows
warn_ind$duplicated <- duplicated(warn_ind)

# Add full NAICS code name
warn_ind$naics_2digit <- kl_warn_ind_alt$naics_2digit

# Merge full notice details
warn_ind_clean <- warn_ind %>%  
  filter(!duplicated) %>% 
  left_join(df_clean) %>% 
  filter(!is.na(company), !is.na(naics_2digit)) %>% 
  mutate(id = row_number())

# Identify most common classification per company
warn_ind_companies <- warn_ind_clean %>% 
  group_by(company_name_clean, naics_2digit) %>% 
  summarize(num_obs = n()) %>% 
  arrange(desc(num_obs)) %>% 
  slice(1) %>% 
  select(-num_obs) %>% 
  ungroup() %>% 
  left_join(df_companies)

# Split into validation and testing sets
warn_ind_companies_validate <- warn_ind_companies[sample(1:nrow(warn_ind_companies), 500), ]
warn_ind_companies_test <- warn_ind_companies[which(!warn_ind_companies$company_name_clean %in% warn_ind_companies_validate$company_name_clean), ]
warn_ind_validate <- warn_ind_clean[sample(1:nrow(warn_ind_clean), 500), ]
warn_ind_test <- warn_ind_clean[which(!warn_ind_clean$id %in% warn_ind_validate$id), ]

# Save data
write_csv(warn_ind_validate, "data/clean/warn_ind_validate.csv")
write_csv(warn_ind_test, "data/clean/warn_ind_test.csv")
write_csv(warn_ind_companies_validate, "data/clean/warn_ind_companies_validate.csv")
write_csv(warn_ind_companies_test, "data/clean/warn_ind_companies_test.csv")
