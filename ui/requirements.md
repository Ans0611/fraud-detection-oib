### Idea

* I want to build a UI for a fraud detection use case.

<br />

### Steps

1. User Uploads a file ( pdf )
2. The file is uploaded and an API call is made to a endpoint that does fraud analysis

   1. This returns results for each fraud-detection module ( present in src folder)

      1. metadata-analysis
      2. font-analysis
   2. Each module returns json in this format which has a "score" between 0-1 and some other additional fields
3. Currently there are only 2 but we have 2 more modules ( reconciliation, language)
4. I then want to show the results in UI

<br />

### How UI should look

Have 2 vertical sections  side by side

1. Section 1: Upload file + show progress of each section

   * Maybe about 40% of width

   * Small section on top to submit and then that uploads the file -> hits the api and waits for the response

   * Then you have like a flowchart with these modules one below other ( some kind of graph/chart maybe) connected one below another maybe with some cool animations

   * As soon as u get response for each module, it should have an animation around it and some tick mark ( before its inprogress animation with yellowish maybe)

   * Have smooth animations once you get for each and then also show the score (scores between 0-1) beside the module shows.

   * <br />
2. Section 2:

   * Maybe 60% width

   * Once you click on the module on left sectino ->  it opens the details in the right pane

   * You get the detauls based on json of each module result

<br />

### Styling

* Modern, Sleek, awesome and cool looking UI

* State of the art animations which look really really cool

* Clean design without any flashy colors

<br />

### Dev

* For now there is no endpoint API, just mock it for now

* Use the README.md in src/metadata and src/metadata to get the sample output json

