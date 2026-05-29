### I want to create a single FastAPI endpoint

1. Endpoint: /fraud\_document\_analysis

   * This should take in a input file ( uploaded via ui- react)

   * This also takes a parameter indicating which module needs to be called

   * This then saves the file locally in a temp directory

   * Then calls  module accordingly

     * src/font-analysis

     * src/metatadata-analysis

   * This returns a response json from the modules ( check the readme in modules for the json response of each module)

#### API Requirements

* Simple API with no CORS and very basic minimal setup

* Calling all apis may take long time so make sure to have longer timeout

* Check all the env files in each metadata n create a sample metadata for me to use

